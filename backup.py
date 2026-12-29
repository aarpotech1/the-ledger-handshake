"""THE LEDGER HANDSHAKE — the house backup: one sealed file for everything the house keeps.

The vault, the ledger book, the stores with their last readings, the Watch
settings, the health marks and the alert log go into one file, sealed with
the master password under AES-256-GCM. Another device opens it with the same
master password — or not at all. Nothing here is readable without it.
"""

from __future__ import annotations

import base64
import json
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import vault as vault_mod

FORMAT_NAME = "ledger-handshake-backup"
FORMAT_VERSION = 1
CIPHER_NAME = "aes-256-gcm"
KDF_NAME = "pbkdf2-hmac-sha256"
_AAD = b"ledger-handshake-backup-v1"
BACKUP_NAME = "ledger-handshake-backup.handshake"

# The house files carried in the backup, by part name and path key.
PARTS = (
    ("vault", "vault"),
    ("book", "book"),
    ("stores", "stores"),
    ("watch", "watch"),
    ("health", "health"),
    ("alerts", "alerts"),
)


class BackupError(Exception):
    """The backup could not be sealed, or does not open under that master password."""


def default_backup_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), BACKUP_NAME)


def _b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(str(text).encode("ascii"))


def _read_json(path: str | None) -> dict:
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: str, data: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
    os.replace(temporary, path)


def gather(paths: dict) -> dict:
    """Read the house files as they stand into one payload."""
    parts: dict = {}
    for name, key in PARTS:
        path = paths.get(key)
        parts[name] = _read_json(path) if path else {}
    return parts


def seal(master_password: str, parts: dict) -> dict:
    """Seal the payload under the master password, in memory only."""
    if not master_password:
        raise BackupError("Enter the vault's master password to seal the backup.")
    salt = secrets.token_bytes(vault_mod.SALT_BYTES)
    iterations = vault_mod.KDF_ITERATIONS
    key = vault_mod.derive_key(master_password, salt, iterations)
    nonce = secrets.token_bytes(vault_mod.NONCE_BYTES)
    plaintext = json.dumps(parts, ensure_ascii=False).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _AAD)
    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "kdf": {"name": KDF_NAME, "iterations": iterations, "salt": _b64e(salt)},
        "cipher": CIPHER_NAME,
        "nonce": _b64e(nonce),
        "ciphertext": _b64e(ciphertext),
    }


def unseal(master_password: str, envelope: dict) -> dict:
    """Open a backup envelope with the master password. Wrong password = BackupError, no partial read."""
    if not isinstance(envelope, dict) or envelope.get("format") != FORMAT_NAME:
        raise BackupError("This file is not a Ledger Handshake backup.")
    if envelope.get("version") != FORMAT_VERSION:
        raise BackupError(f"Unsupported backup version: {envelope.get('version')!r}")
    if envelope.get("cipher") != CIPHER_NAME:
        raise BackupError("Unsupported backup cipher.")
    try:
        kdf = envelope["kdf"]
        if not isinstance(kdf, dict) or kdf.get("name") != KDF_NAME:
            raise BackupError("Unsupported backup key derivation.")
        salt = _b64d(kdf["salt"])
        iterations = int(kdf["iterations"])
        nonce = _b64d(envelope["nonce"])
        ciphertext = _b64d(envelope["ciphertext"])
    except BackupError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise BackupError(f"The backup file is damaged: {exc}") from exc
    if iterations < 1:
        raise BackupError("The backup file has an invalid key derivation count.")
    if not master_password:
        raise BackupError("Enter the master password to open the backup.")
    try:
        key = vault_mod.derive_key(master_password, salt, iterations)
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, _AAD)
    except InvalidTag:
        raise BackupError("Wrong master password — the backup did not open. Nothing was changed.")
    except ValueError as exc:
        raise BackupError(f"The backup file is damaged: {exc}") from exc
    try:
        parts = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError(f"The backup contents are damaged: {exc}") from exc
    if not isinstance(parts, dict):
        raise BackupError("The backup contents are damaged.")
    return parts


def write_backup(path: str, master_password: str, parts: dict) -> str:
    """Write the sealed backup file, whole, in one move. Returns the path written."""
    envelope = seal(master_password, parts)
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(envelope, handle, indent=2)
    os.replace(temporary, path)
    return path


def restore(path: str, master_password: str, paths: dict) -> dict:
    """Open the backup first, then write every file whole. A file that does not open changes nothing."""
    if not os.path.exists(path):
        raise BackupError(f"No backup file stands at {path}.")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            envelope = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"The backup file could not be read: {exc}") from exc
    parts = unseal(master_password, envelope)

    written = 0
    for name, key in PARTS:
        target = paths.get(key)
        if target and isinstance(parts.get(name), dict) and parts[name]:
            _write_json(target, parts[name])
            written += 1

    book_part = parts.get("book") if isinstance(parts.get("book"), dict) else {}
    stores_part = parts.get("stores") if isinstance(parts.get("stores"), dict) else {}
    health_part = parts.get("health") if isinstance(parts.get("health"), dict) else {}
    alerts_part = parts.get("alerts") if isinstance(parts.get("alerts"), dict) else {}
    return {
        "written": written,
        "records": len(book_part.get("records", []) or []) + len(book_part.get("cash", []) or []),
        "stores": len(stores_part.get("stores", []) or []),
        "rejected": len(health_part.get("rejected", {}) or {}),
        "alerts": len(alerts_part.get("alerts", []) or []),
        "watch": bool(parts.get("watch")),
    }
