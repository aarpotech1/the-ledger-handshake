"""THE LEDGER HANDSHAKE — the Alerts log: every alert kept, with its store and the time it fired.

What the Watch and the bell raise is written here, on the owner's own
device, so no alert is lost when the program closes or the book rests.
Report on change only stands: an alert is written when something moved.
"""

from __future__ import annotations

import datetime
import json
import os

ALERT_KINDS = (
    "payout landed",
    "gate changed",
    "duplicate listing",
    "store dark",
    "price changed",
    "first sale",
    "sale",
)


def default_alerts_path() -> str:
    """The log lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.alerts.json")


def _now_stamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


class Alerts:
    """The saved log of every alert: newest first to the eye, and kept on disk."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_alerts_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self._alerts: list[dict] = []
        for item in data.get("alerts", []):
            if isinstance(item, dict) and str(item.get("message", "")).strip():
                self._alerts.append({
                    "id": int(item.get("id", 0) or 0),
                    "kind": str(item.get("kind", "sale")),
                    "store": str(item.get("store", "")),
                    "message": str(item.get("message", "")),
                    "source": str(item.get("source", "")),
                    "at": str(item.get("at", "")),
                    "read": bool(item.get("read", False)),
                })
        self._next_id = max([alert["id"] for alert in self._alerts] + [0]) + 1

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "ledger-alerts", "version": 1, "alerts": self._alerts}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def add(self, kind: str, store: str, message: str, source: str = "", at: str | None = None) -> dict:
        """Write one alert to the log. The time it fired is kept with it."""
        if kind not in ALERT_KINDS:
            raise ValueError(f"Unknown alert kind: {kind!r}")
        alert = {
            "id": self._next_id,
            "kind": kind,
            "store": str(store or "").strip(),
            "message": str(message or "").strip(),
            "source": str(source or ""),
            "at": str(at or _now_stamp()),
            "read": False,
        }
        if not alert["message"]:
            raise ValueError("An alert carries its message.")
        self._next_id += 1
        self._alerts.append(alert)
        self.save()
        return dict(alert)

    def rows(self) -> list[dict]:
        """Newest first, for the Alerts tab."""
        return [dict(alert) for alert in reversed(self._alerts)]

    def unread(self) -> int:
        return sum(1 for alert in self._alerts if not alert["read"])

    def mark_read(self, alert_id: int) -> None:
        for alert in self._alerts:
            if alert["id"] == alert_id:
                alert["read"] = True
                self.save()
                return

    def mark_all_read(self) -> None:
        for alert in self._alerts:
            alert["read"] = True
        self.save()

    def clear(self) -> None:
        self._alerts = []
        self.save()
