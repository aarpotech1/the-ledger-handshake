"""THE HANDSHAKE — the Verifier: the second gate before the vault opens.

After the master password, an owner who set a second gate must answer it
before the vault opens: a security question set, a one-time code list, or a
local confirm code for a second device.

The gate's secrets live inside the encrypted vault file, stored as salted
PBKDF2 hashes — never in plain text on disk. A refused answer says only that
the gate did not open, never which part was wrong. The gate can only be set,
changed or removed from inside the open vault.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

import vault

HASH_ITERATIONS = 120_000
SALT_BYTES = 16

GATE_SECURITY = "security"
GATE_CODES = "codes"
GATE_LOCAL = "local"


class VerifierError(Exception):
    """Something is wrong with the Verifier or its gate."""


def _normalize(text: str) -> str:
    return str(text).strip().lower()


def _new_salt() -> str:
    return secrets.token_bytes(SALT_BYTES).hex()


def _hash_secret(secret: str, salt_hex: str) -> str:
    salt = bytes.fromhex(salt_hex)
    return hashlib.pbkdf2_hmac(
        "sha256", _normalize(secret).encode("utf-8"), salt, HASH_ITERATIONS
    ).hex()


def _matches(secret: str, salt_hex: str, digest: str) -> bool:
    if not salt_hex or not digest:
        return False
    try:
        candidate = _hash_secret(secret, salt_hex)
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)


class Verifier:
    """The gate between the master password and the open vault."""

    def __init__(self, vault_obj: vault.Vault):
        self.vault = vault_obj
        self._pending: dict | None = None

    # -- the gate as it stands -------------------------------------------

    def gate(self) -> dict:
        state = self.vault.verifier
        if not isinstance(state, dict):
            return {"type": None}
        return state

    def gate_type(self) -> str | None:
        return self.gate().get("type")

    def has_gate(self) -> bool:
        return self.gate_type() is not None

    def description(self) -> str:
        """The gate in plain words, for the face."""
        gate = self.gate()
        kind = gate.get("type")
        if kind == GATE_SECURITY:
            count = len(gate.get("questions", []))
            return f"security questions ({count})"
        if kind == GATE_CODES:
            codes = gate.get("codes", [])
            left = sum(1 for code in codes if not code.get("used"))
            return f"one-time code list ({left} left of {len(codes)})"
        if kind == GATE_LOCAL:
            return "local confirm code for a second device"
        return "no second gate"

    # -- opening: master password, then the gate -------------------------

    @property
    def awaiting_gate(self) -> bool:
        return self._pending is not None

    def begin(self, master_password: str) -> dict | None:
        """Check the master password.

        If a second gate is set, return its challenge and keep the vault
        sealed until verify() answers it. If no gate is set, the vault opens
        and None is returned.
        """
        self._pending = None
        state = self.vault.decrypt(master_password)
        gate = state.get("verifier") or {"type": None}
        if not gate.get("type"):
            self.vault.open_decrypted(state)
            return None
        self._pending = state
        if gate["type"] == GATE_SECURITY:
            return {"type": GATE_SECURITY, "questions": list(gate.get("questions", []))}
        if gate["type"] == GATE_CODES:
            return {"type": GATE_CODES}
        return {"type": GATE_LOCAL}

    def verify(self, answer) -> bool:
        """Answer the waiting gate. True opens the vault; False refuses it plainly."""
        if self._pending is None:
            raise VerifierError("No gate is waiting. Enter the master password first.")
        state = self._pending
        gate = dict(state["verifier"])
        kind = gate.get("type")
        ok = False
        if kind == GATE_SECURITY:
            given = answer if isinstance(answer, (list, tuple)) else [answer]
            expected = gate.get("answers", [])
            salt_hex = gate.get("salt", "")
            if len(given) == len(expected) and expected:
                # Check every answer, so a half-right set reveals nothing.
                ok = True
                for secret, digest in zip(given, expected):
                    if not _matches(str(secret), salt_hex, digest):
                        ok = False
        elif kind == GATE_CODES:
            given = str(answer)
            salt_hex = gate.get("salt", "")
            codes = [dict(code) for code in gate.get("codes", [])]
            for code in codes:
                if not code.get("used") and _matches(given, salt_hex, code.get("hash", "")):
                    code["used"] = True
                    gate["codes"] = codes
                    ok = True
                    break
        elif kind == GATE_LOCAL:
            ok = _matches(str(answer), gate.get("salt", ""), gate.get("hash", ""))
        if not ok:
            return False
        new_state = dict(state)
        new_state["verifier"] = gate
        self.vault.open_decrypted(new_state)
        self._pending = None
        if kind == GATE_CODES:
            # Persist the used-up mark for the one-time code, encrypted.
            self.vault.save()
        return True

    def cancel(self) -> None:
        """Drop the waiting gate; the vault stays sealed."""
        self._pending = None

    # -- setting, changing, removing the gate (open vault only) ----------

    def _require_open(self) -> None:
        if not self.vault.is_open:
            raise VerifierError(
                "The second gate can only be changed from inside the open vault."
            )

    def set_security_questions(self, pairs) -> None:
        self._require_open()
        clean = []
        for item in pairs:
            question = str(item[0]).strip() if item and len(item) > 0 else ""
            answer = str(item[1]).strip() if item and len(item) > 1 else ""
            if not question:
                raise VerifierError("Every security question needs its question written out.")
            if not answer:
                raise VerifierError("Every security question needs an answer.")
            clean.append((question, answer))
        if not clean:
            raise VerifierError("Add at least one security question.")
        salt = _new_salt()
        self.vault.set_verifier(
            {
                "type": GATE_SECURITY,
                "salt": salt,
                "questions": [question for question, _ in clean],
                "answers": [_hash_secret(answer, salt) for _, answer in clean],
            }
        )

    def set_one_time_codes(self, codes) -> None:
        self._require_open()
        cleaned = []
        seen = set()
        for raw in codes:
            code = str(raw).strip()
            if not code:
                continue
            key = _normalize(code)
            if key in seen:
                raise VerifierError("Every code in the list must be different.")
            seen.add(key)
            cleaned.append(code)
        if not cleaned:
            raise VerifierError("Write at least one one-time code.")
        salt = _new_salt()
        self.vault.set_verifier(
            {
                "type": GATE_CODES,
                "salt": salt,
                "codes": [
                    {"hash": _hash_secret(code, salt), "used": False} for code in cleaned
                ],
            }
        )

    def set_local_code(self, code) -> None:
        self._require_open()
        code = str(code).strip()
        if not code:
            raise VerifierError("Write the local confirm code that lives on your second device.")
        salt = _new_salt()
        self.vault.set_verifier(
            {
                "type": GATE_LOCAL,
                "salt": salt,
                "hash": _hash_secret(code, salt),
            }
        )

    def remove_gate(self) -> None:
        self._require_open()
        self.vault.set_verifier({"type": None})
