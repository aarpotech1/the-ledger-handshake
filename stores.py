"""THE LEDGER — the stores: every store on one page, health flagged in plain words.

A store that cannot take money is flagged CANNOT SELL, never silently counted.
A store whose health was not read says NOT READ. Two listings with the same
name on the same store are flagged by name. Readers join store by store and
each asks the open Handshake vault for its key.
"""

from __future__ import annotations

import datetime
import json
import os

CANNOT_SELL = "CANNOT SELL"
CAN_SELL = "CAN SELL"
NOT_READ = "NOT READ"
OWNER_ENTERED = "OWNER-ENTERED"


class StoreError(Exception):
    """Something is wrong with the store or the action asked of it."""


class RateLimited(Exception):
    """The store said stop — stop dead, never hammer."""

    def __init__(self, store: str, status: int):
        super().__init__(
            f"{store} answered {status} — rate limited. Stopped dead until the next sweep."
        )
        self.store = store
        self.status = status


def check_rate_limit(store: str, status: int | None) -> None:
    """Stop dead on any rate-limit answer (429 Too Many Requests, 503 Unavailable)."""
    if status in (429, 503):
        raise RateLimited(store, status)


def _now_stamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def default_stores_path() -> str:
    """The stores list lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.stores.json")


def flag_of(store: dict) -> str:
    """The store's health in plain words: CAN SELL, CANNOT SELL, or NOT READ."""
    can_sell = store.get("can_sell")
    if can_sell is True:
        return CAN_SELL
    if can_sell is False:
        return CANNOT_SELL
    return NOT_READ


def duplicate_listings(listings) -> list[str]:
    """Names that appear on two or more listings of the same store."""
    counts: dict[str, int] = {}
    for item in listings or []:
        name = str(item.get("name", "")).strip().lower() if isinstance(item, dict) else ""
        if name:
            counts[name] = counts.get(name, 0) + 1
    return sorted(name for name, count in counts.items() if count > 1)


class Stores:
    """The stores in the watch, kept in one small file on this device."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_stores_path()
        self._stores: list[dict] = []
        if data is None:
            data = self._read()
        for item in (data or {}).get("stores", []):
            if isinstance(item, dict) and str(item.get("name", "")).strip():
                self._stores.append({
                    "name": str(item["name"]).strip(),
                    "can_sell": item.get("can_sell") if item.get("can_sell") in (True, False) else None,
                    "health_note": str(item.get("health_note", NOT_READ)),
                    "source": str(item.get("source", NOT_READ)),
                    "read_at": str(item.get("read_at", "")),
                    "listings": [dict(listing) for listing in item.get("listings", []) if isinstance(listing, dict)],
                    "reading": dict(item.get("reading", {})) if isinstance(item.get("reading"), dict) else {},
                })

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "ledger-stores", "version": 1, "stores": self._stores}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def names(self) -> list[str]:
        return [store["name"] for store in self._stores]

    def get(self, name: str) -> dict | None:
        wanted = str(name or "").strip().lower()
        for store in self._stores:
            if store["name"].lower() == wanted:
                return dict(store)
        return None

    def rows(self) -> list[dict]:
        out = []
        for store in self._stores:
            row = dict(store)
            row["flag"] = flag_of(store)
            out.append(row)
        return out

    def add(self, name: str) -> dict:
        name = str(name or "").strip()
        if not name:
            raise StoreError("Give the store its name.")
        if self.get(name) is not None:
            raise StoreError(f"{name} is already in the watch.")
        store = {
            "name": name,
            "can_sell": None,
            "health_note": NOT_READ,
            "source": NOT_READ,
            "read_at": "",
            "listings": [],
        }
        self._stores.append(store)
        self.save()
        return dict(store)

    def _index(self, name: str) -> int:
        for index, store in enumerate(self._stores):
            if store["name"].lower() == str(name or "").strip().lower():
                return index
        raise StoreError(f"{name} is not in the watch yet.")

    def set_health(self, name: str, can_sell: bool, note: str, source: str, read_at: str | None = None) -> dict:
        index = self._index(name)
        self._stores[index]["can_sell"] = bool(can_sell)
        self._stores[index]["health_note"] = str(note or ("checkout live" if can_sell else "cannot take money"))
        self._stores[index]["source"] = str(source or NOT_READ)
        self._stores[index]["read_at"] = str(read_at or _now_stamp())
        self.save()
        return dict(self._stores[index])

    def set_listings(self, name: str, listings, source: str, read_at: str | None = None) -> list[str]:
        """Store a store's listings; returns the names that are listed twice."""
        index = self._index(name)
        self._stores[index]["listings"] = [dict(item) for item in listings if isinstance(item, dict)]
        self._stores[index]["source"] = str(source or NOT_READ)
        self._stores[index]["read_at"] = str(read_at or _now_stamp())
        self.save()
        return duplicate_listings(self._stores[index]["listings"])

    def set_reading(self, name: str, reading: dict) -> None:
        """Keep the last reading's figures (each stamped with its source and read time)."""
        index = self._index(name)
        self._stores[index]["reading"] = dict(reading) if isinstance(reading, dict) else {}
        self.save()
