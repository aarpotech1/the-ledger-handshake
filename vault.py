"""THE HANDSHAKE — the Vault: encrypted password store.

One master password opens the vault. The master password is never stored
anywhere; it derives the AES-256-GCM key in memory only (PBKDF2-HMAC-SHA256
with a random salt, and a fresh nonce on every write). Wrong master password
means the file does not open — no back door, no partial load.

Everything lives on the owner's device. Nothing here touches a network.
"""

from __future__ import annotations

import base64
import copy
import datetime
import hashlib
import json
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

FORMAT_NAME = "handshake-vault"
FORMAT_VERSION = 1
CIPHER_NAME = "aes-256-gcm"
KDF_NAME = "pbkdf2-hmac-sha256"
KDF_ITERATIONS = 600_000
SALT_BYTES = 16
NONCE_BYTES = 12
KEY_BYTES = 32

# How an account signs in. The owner picks one per entry.
SIGN_IN_OPTIONS = [
    "password",
    "Google",
    "code by email",
    "code by text",
    "passkey",
    "app approval",
]

# Every field an entry holds.
ENTRY_FIELDS = (
    "site",
    "username",
    "password",
    "email",
    "sign_in",
    "linked_accounts",
    "last_verified",
    "notes",
)

_AAD = b"the-handshake-vault-v1"


class VaultError(Exception):
    """Something is wrong with the vault or the action asked of it."""


class VaultNotFound(VaultError):
    """No vault file exists at this location yet."""


class VaultCorrupt(VaultError):
    """The vault file could not be read as a Handshake vault."""


class WrongMasterPassword(VaultError):
    """The master password did not derive the key — the vault stays sealed."""


def today() -> str:
    """Today's date as YYYY-MM-DD."""
    return datetime.date.today().isoformat()


def derive_key(master_password: str, salt: bytes, iterations: int = KDF_ITERATIONS) -> bytes:
    """Derive the 32-byte AES-256 key from the master password and salt, in memory."""
    if not master_password:
        raise ValueError("A master password is required.")
    return hashlib.pbkdf2_hmac(
        "sha256", master_password.encode("utf-8"), salt, iterations, dklen=KEY_BYTES
    )


def blank_entry() -> dict:
    """A fresh entry with every field present and sensible defaults."""
    entry = {field: "" for field in ENTRY_FIELDS}
    entry["sign_in"] = SIGN_IN_OPTIONS[0]
    entry["last_verified"] = today()
    return entry


def clean_entry(data: dict | None) -> dict:
    """Normalize any entry into the exact set of fields, as text."""
    source = data if isinstance(data, dict) else {}
    entry = {}
    for field in ENTRY_FIELDS:
        value = source.get(field, "")
        entry[field] = "" if value is None else str(value)
    if entry["sign_in"] not in SIGN_IN_OPTIONS:
        entry["sign_in"] = SIGN_IN_OPTIONS[0]
    return entry


def _b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


# Gate types the Verifier can set. None = no second gate.
GATE_TYPES = (None, "security", "codes", "local")


def clean_verifier(data) -> dict:
    """Normalize the stored second-gate state; anything unknown becomes no gate."""
    if not isinstance(data, dict) or data.get("type") not in GATE_TYPES:
        return {"type": None}
    kind = data["type"]
    if kind == "security":
        questions = [str(q) for q in data.get("questions", []) if str(q).strip()]
        answers = [str(a) for a in data.get("answers", [])]
        if not questions or len(questions) != len(answers):
            return {"type": None}
        return {
            "type": "security",
            "salt": str(data.get("salt", "")),
            "questions": questions,
            "answers": answers,
        }
    if kind == "codes":
        codes = []
        for item in data.get("codes", []):
            if isinstance(item, dict) and item.get("hash"):
                codes.append({"hash": str(item["hash"]), "used": bool(item.get("used", False))})
        if not codes:
            return {"type": None}
        return {"type": "codes", "salt": str(data.get("salt", "")), "codes": codes}
    if kind == "local":
        if not data.get("hash"):
            return {"type": None}
        return {"type": "local", "salt": str(data.get("salt", "")), "hash": str(data["hash"])}
    return {"type": None}


def default_vault_path() -> str:
    """The vault file lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.vault")


class Vault:
    """The encrypted vault file and its entries. Sealed until opened."""

    def __init__(self, path: str | None = None):
        self.path = path or default_vault_path()
        self._key: bytes | None = None
        self._salt: bytes | None = None
        self._iterations: int | None = None
        self._entries: list[dict] = []
        self._verifier: dict | None = None

    # -- state -----------------------------------------------------------

    @property
    def is_open(self) -> bool:
        return self._key is not None

    @property
    def exists(self) -> bool:
        return os.path.exists(self.path)

    @property
    def entries(self) -> list[dict]:
        """Copies of the entries; empty while sealed."""
        return [dict(entry) for entry in self._entries]

    @property
    def verifier(self) -> dict | None:
        """A copy of the second-gate state; None while sealed."""
        if self._verifier is None:
            return None
        return copy.deepcopy(self._verifier)

    def set_verifier(self, state: dict) -> None:
        """Store a new second-gate state (encrypted), only while the vault is open."""
        if not self.is_open:
            raise VaultError("The vault is sealed — the second gate can only be changed from inside.")
        self._verifier = clean_verifier(state)
        self.save()

    # -- opening and sealing --------------------------------------------

    def create(self, master_password: str) -> None:
        """First run: make a new encrypted vault with an empty entry list."""
        if self.exists:
            raise VaultError("A vault already exists at this location.")
        salt = secrets.token_bytes(SALT_BYTES)
        iterations = KDF_ITERATIONS
        key = derive_key(master_password, salt, iterations)
        self._key = key
        self._salt = salt
        self._iterations = iterations
        self._entries = []
        self._verifier = {"type": None}
        self.save()

    def open(self, master_password: str) -> None:
        """Open the vault file. Wrong password = WrongMasterPassword, no partial load."""
        state = self.decrypt(master_password)
        self.open_decrypted(state)

    def decrypt(self, master_password: str) -> dict:
        """Decrypt and check the master password without opening the vault.

        Returns the decrypted state (key, salt, iterations, entries, verifier).
        The Verifier uses this so the second gate can be asked before the
        vault opens, and nothing is shown until the gate answers.
        """
        if not self.exists:
            raise VaultNotFound("No vault file exists yet. Create one on first run.")
        if not master_password:
            raise WrongMasterPassword("Enter your master password.")
        raw = self._read_envelope()
        kdf = raw["kdf"]
        try:
            salt = _b64d(kdf["salt"])
            iterations = int(kdf["iterations"])
            nonce = _b64d(raw["nonce"])
            ciphertext = _b64d(raw["ciphertext"])
        except (KeyError, TypeError, ValueError) as exc:
            raise VaultCorrupt(f"The vault file is damaged: {exc}") from exc
        if iterations < 1:
            raise VaultCorrupt("The vault file has an invalid key derivation count.")
        key = derive_key(master_password, salt, iterations)
        try:
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, _AAD)
        except InvalidTag:
            raise WrongMasterPassword("Wrong master password — the vault did not open.")
        except ValueError as exc:
            raise VaultCorrupt(f"The vault file is damaged: {exc}") from exc
        try:
            data = json.loads(plaintext.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise VaultCorrupt(f"The vault contents are damaged: {exc}") from exc
        if not isinstance(data, dict):
            raise VaultCorrupt("The vault contents are damaged.")
        entries = []
        for item in data.get("entries", []):
            if isinstance(item, dict):
                entries.append(clean_entry(item))
        return {
            "key": key,
            "salt": salt,
            "iterations": iterations,
            "entries": entries,
            "verifier": clean_verifier(data.get("verifier")),
        }

    def open_decrypted(self, state: dict) -> None:
        """Open the vault from a state already decrypted by decrypt()."""
        self._key = state["key"]
        self._salt = state["salt"]
        self._iterations = state["iterations"]
        self._entries = [clean_entry(entry) for entry in state.get("entries", [])]
        self._verifier = clean_verifier(state.get("verifier"))

    def seal(self) -> None:
        """Turn the vault OFF: forget the key and the entries. Nothing read, nothing written."""
        self._key = None
        self._salt = None
        self._iterations = None
        self._entries = []
        self._verifier = None

    # -- reading and writing the file ------------------------------------

    def _read_envelope(self) -> dict:
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except OSError as exc:
            raise VaultCorrupt(f"The vault file could not be read: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise VaultCorrupt(f"The vault file is not valid JSON: {exc}") from exc
        if not isinstance(raw, dict) or raw.get("format") != FORMAT_NAME:
            raise VaultCorrupt("This file is not a Handshake vault.")
        if raw.get("version") != FORMAT_VERSION:
            raise VaultCorrupt(f"Unsupported vault version: {raw.get('version')!r}")
        if raw.get("cipher") != CIPHER_NAME:
            raise VaultCorrupt("Unsupported vault cipher.")
        if not isinstance(raw.get("kdf"), dict) or raw["kdf"].get("name") != KDF_NAME:
            raise VaultCorrupt("Unsupported key derivation.")
        return raw

    def save(self) -> None:
        """Write the entries to the vault file, encrypted, with a fresh nonce."""
        if not self.is_open:
            raise VaultError("The vault is sealed — nothing is written while it is OFF.")
        payload = {
            "entries": self._entries,
            "verifier": self._verifier or {"type": None},
        }
        plaintext = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        nonce = secrets.token_bytes(NONCE_BYTES)
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext, _AAD)
        envelope = {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "kdf": {
                "name": KDF_NAME,
                "iterations": self._iterations,
                "salt": _b64e(self._salt),
            },
            "cipher": CIPHER_NAME,
            "nonce": _b64e(nonce),
            "ciphertext": _b64e(ciphertext),
        }
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(envelope, handle, indent=2)
        os.replace(temporary, self.path)

    # -- entries ---------------------------------------------------------

    def add_entry(self, entry: dict | None = None) -> int:
        """Add a new entry, save, and return its index."""
        if not self.is_open:
            raise VaultError("The vault is sealed — turn it ON first.")
        item = clean_entry(entry)
        self._entries.append(item)
        self.save()
        return len(self._entries) - 1

    def update_entry(self, index: int, entry: dict) -> None:
        """Replace the entry at index, save."""
        if not self.is_open:
            raise VaultError("The vault is sealed — turn it ON first.")
        if not 0 <= index < len(self._entries):
            raise IndexError("No such entry.")
        self._entries[index] = clean_entry(entry)
        self.save()

    def delete_entry(self, index: int) -> None:
        """Delete the entry at index, save."""
        if not self.is_open:
            raise VaultError("The vault is sealed — turn it ON first.")
        if not 0 <= index < len(self._entries):
            raise IndexError("No such entry.")
        del self._entries[index]
        self.save()
