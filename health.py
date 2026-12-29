"""THE HANDSHAKE — the Health Check: the stale-key alarm and the Account Map.

A key a site refused is marked rejected in one tap and flagged until it is
replaced. A key untouched for a year is marked for a test opening. The
Account Map draws every account on its spoke from the email it hangs on,
with the exact username and the road each site signs in by.
"""

from __future__ import annotations

import datetime
import json
import os

STALE_LABEL = "STALE KEY — REJECTED"
DUE_LABEL = "DUE FOR A TEST OPENING"
TEST_AFTER_DAYS = 365


def today_date() -> datetime.date:
    return datetime.date.today()


def default_health_path() -> str:
    """The stale marks live beside the vault, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.health.json")


class Health:
    """The stale marks. No passwords here — only which site's key was refused, and when."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_health_path()
        if data is None:
            data = self._read()
        rejected = data.get("rejected", {}) if isinstance(data, dict) else {}
        self._rejected: dict[str, str] = {}
        if isinstance(rejected, dict):
            for site, stamp in rejected.items():
                if str(site).strip():
                    self._rejected[str(site).strip().lower()] = str(stamp)

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "handshake-health", "version": 1, "rejected": self._rejected}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def mark_rejected(self, site: str, when: datetime.date | None = None) -> None:
        key = str(site or "").strip().lower()
        if not key:
            raise ValueError("Name the site whose key was refused.")
        self._rejected[key] = (when or today_date()).isoformat()
        self.save()

    def clear_rejected(self, site: str) -> None:
        key = str(site or "").strip().lower()
        if key in self._rejected:
            del self._rejected[key]
            self.save()

    def is_rejected(self, site: str) -> bool:
        return str(site or "").strip().lower() in self._rejected

    def stale_entries(self, entries) -> list[dict]:
        """Entries whose key was refused and not yet replaced."""
        return [dict(entry) for entry in entries if self.is_rejected(entry.get("site", ""))]

    def due_for_test(self, entries, today: datetime.date | None = None) -> list[dict]:
        """Entries untouched for a year, or never verified — test opening due."""
        today = today or today_date()
        due = []
        for entry in entries:
            try:
                last = datetime.date.fromisoformat(str(entry.get("last_verified", ""))[:10])
            except ValueError:
                due.append(dict(entry))
                continue
            if (today - last).days >= TEST_AFTER_DAYS:
                due.append(dict(entry))
        return due


def anchor_of(entry: dict) -> str:
    """The account an entry hangs on: its email, else its username."""
    email = str(entry.get("email", "")).strip()
    if email:
        return email
    return str(entry.get("username", "")).strip() or "(no account named)"


def account_map(entries) -> dict:
    """Every account on its spoke from the anchor it hangs on."""
    spokes: dict[str, list[dict]] = {}
    for entry in entries:
        anchor = anchor_of(entry)
        spokes.setdefault(anchor, []).append({
            "site": str(entry.get("site", "")).strip() or "(no site)",
            "username": str(entry.get("username", "")).strip() or "(no username)",
            "sign_in": str(entry.get("sign_in", "")).strip() or "password",
            "linked_accounts": str(entry.get("linked_accounts", "")).strip(),
        })
    return spokes


def account_map_text(entries) -> str:
    """The Account Map as plain lines: the anchor at the center, each account on its spoke."""
    spokes = account_map(entries)
    if not spokes:
        return "No accounts in the vault yet — the map is empty."
    lines = []
    for anchor in sorted(spokes, key=str.lower):
        lines.append(anchor)
        items = sorted(spokes[anchor], key=lambda item: item["site"].lower())
        for index, item in enumerate(items):
            branch = "`-" if index == len(items) - 1 else "|-"
            line = f"  {branch} {item['site']} — {item['username']} — signs in: {item['sign_in']}"
            if item["linked_accounts"]:
                line += f" ({item['linked_accounts']})"
            lines.append(line)
        lines.append("")
    return "\n".join(lines).rstrip()
