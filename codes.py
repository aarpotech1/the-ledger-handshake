"""THE HANDSHAKE — the Verifier's code discipline: a code requested is a code spent.

Each site that asks for a code allows only so many a day. The counter
keeps requests per site per day, resets at midnight, warns before a
request that would trip the limit, and names the road the code takes
before a code is ever requested.
"""

from __future__ import annotations

import datetime
import json
import os

DEFAULT_DAILY_LIMIT = 5
MAX_DAILY_LIMIT = 50


def default_codes_path() -> str:
    """The counters live beside the health marks, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.codes.json")


def _today(when: datetime.date | None = None) -> str:
    return (when or datetime.date.today()).isoformat()


class CodeDiscipline:
    """Code requests counted per site per day, with each site's own limit."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_codes_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self._rows: dict[str, dict] = {}
        rows = data.get("sites") if isinstance(data.get("sites"), dict) else {}
        for site, row in rows.items():
            if isinstance(row, dict) and str(site).strip():
                self._rows[str(site).strip().lower()] = {
                    "date": str(row.get("date", "")),
                    "count": int(row.get("count", 0) or 0),
                    "limit": int(row.get("limit", DEFAULT_DAILY_LIMIT) or DEFAULT_DAILY_LIMIT),
                }

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "handshake-codes", "version": 1, "sites": self._rows}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def _row(self, site: str, when: datetime.date | None = None) -> dict:
        key = str(site or "").strip().lower()
        if not key:
            raise ValueError("Name the site the code is asked of.")
        row = self._rows.setdefault(key, {"date": _today(when), "count": 0, "limit": DEFAULT_DAILY_LIMIT})
        if row["date"] != _today(when):
            # Midnight: a new day, a fresh count.
            row["date"] = _today(when)
            row["count"] = 0
        return row

    def limit_for(self, site: str) -> int:
        return int(self._row(site)["limit"])

    def set_limit(self, site: str, limit) -> None:
        try:
            value = int(str(limit).strip())
        except (TypeError, ValueError):
            raise ValueError("A daily limit is a whole number (1 to 50).")
        if not 1 <= value <= MAX_DAILY_LIMIT:
            raise ValueError("A daily limit is a whole number (1 to 50).")
        self._row(site)["limit"] = value
        self.save()

    def count_for(self, site: str) -> int:
        return int(self._row(site)["count"])

    def left(self, site: str) -> int:
        row = self._row(site)
        return max(0, row["limit"] - row["count"])

    def warning_for(self, site: str) -> str | None:
        """Plain warning when another request would trip the site's daily limit."""
        row = self._row(site)
        if row["count"] >= row["limit"]:
            return (
                f"{str(site).strip()} has reached its daily limit of {row['limit']} code request(s) — "
                "another request would trip it."
            )
        return None

    def record_request(self, site: str, when: datetime.date | None = None) -> dict:
        """Count one code request for today. Beyond the limit, tripped is True."""
        row = self._row(site, when)
        row["count"] += 1
        self.save()
        return {
            "site": str(site).strip(),
            "count": row["count"],
            "limit": row["limit"],
            "left": max(0, row["limit"] - row["count"]),
            "tripped": row["count"] > row["limit"],
        }


def road_for(entry: dict) -> str:
    """Which road this account's code takes, in plain words, before a code is requested."""
    site = str(entry.get("site", "")).strip() or "This account"
    kind = str(entry.get("sign_in", "")).strip() or "password"
    email = str(entry.get("email", "")).strip()
    linked = str(entry.get("linked_accounts", "")).strip()
    if kind == "code by email":
        road = f"code by email → {email or '(no email written on this entry)'}"
    elif kind == "code by text":
        road = "code by text → the phone on the account"
    elif kind in ("Google", "passkey", "app approval"):
        road = f"signs in by {kind} — no code asked"
    else:
        road = "signs in by password — no code asked"
    if linked:
        road += f" · {linked}"
    return f"{site}: {road}"
