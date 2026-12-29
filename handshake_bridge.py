"""THE LEDGER HANDSHAKE — the handshake between the Ledger and the Vault.

The Ledger holds no passwords of its own: it asks the open Handshake vault
for the key it needs, uses it for that one read, and keeps nothing.
"""

from __future__ import annotations

import vault


class KeyUnavailable(Exception):
    """The vault is sealed, or holds no key for that store."""


def key_for(vault_obj: vault.Vault, site: str) -> str:
    """Ask the open vault for the key of a store. Nothing is cached or written."""
    if not vault_obj.is_open:
        raise KeyUnavailable("The vault is sealed — the Ledger holds no keys of its own.")
    wanted = str(site or "").strip().lower()
    if not wanted:
        raise KeyUnavailable("Name the store whose key is asked for.")
    for entry in vault_obj.entries:
        if str(entry.get("site", "")).strip().lower() == wanted and entry.get("password"):
            return entry["password"]
    raise KeyUnavailable(f"No key for {site} in the vault.")


def has_key(vault_obj: vault.Vault, site: str) -> bool:
    """True when the vault is open and holds a key for that store."""
    try:
        key_for(vault_obj, site)
        return True
    except KeyUnavailable:
        return False
