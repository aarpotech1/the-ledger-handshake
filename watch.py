"""THE LEDGER HANDSHAKE — the Watch: the sweep on the owner's schedule, and report on change only.

A sweep at the time the owner sets (08:46 by default) and a full read
whenever the book opens. Silence when nothing moved; an alert the moment
something does: a payout landed, a gate opened or shut, a duplicate listing,
a store gone dark, a listing's price changed. The first sale on any store
rings loud — that bell lives in face.py, and bell.py carries the alert.
"""

from __future__ import annotations

import datetime
import json
import os

DEFAULT_SWEEP_AT = "08:46"
DEFAULT_DARK_HOURS = 24
NOT_READ = "NOT READ"


def _now() -> datetime.datetime:
    return datetime.datetime.now()


def default_watch_path() -> str:
    """The Watch's settings and snapshots live beside the program, on the owner's device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.watch.json")


def parse_time(text: str) -> datetime.time:
    """'HH:MM' in 24 hours; anything else is refused plainly."""
    parts = str(text or "").strip().split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError("The sweep time is written HH:MM, in 24 hours (08:46 is the house's morning check).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("The sweep time is written HH:MM, in 24 hours (08:46 is the house's morning check).")
    return datetime.time(hour, minute)


def _pending_value(figures: dict) -> float | None:
    figure = figures.get("payouts") if isinstance(figures, dict) else None
    value = figure.get("value") if isinstance(figure, dict) else None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 2)
    return None


def _figure_value(figures: dict, key: str):
    figure = figures.get(key) if isinstance(figures, dict) else None
    return figure.get("value") if isinstance(figure, dict) else None


def _price_signature(listings) -> str:
    parts = []
    for item in listings or []:
        if isinstance(item, dict):
            name = str(item.get("name", "")).strip().lower()
            price = item.get("price")
            if name:
                parts.append(f"{name}={price}")
    return "|".join(sorted(parts))


class Watch:
    """The schedule, the dark span, and the last snapshot of every store."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_watch_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self.sweep_at = str(data.get("sweep_at", DEFAULT_SWEEP_AT))
        self.dark_after_hours = int(data.get("dark_after_hours", DEFAULT_DARK_HOURS) or DEFAULT_DARK_HOURS)
        self.last_sweep = str(data.get("last_sweep", ""))
        self._snapshots = data.get("snapshots") if isinstance(data.get("snapshots"), dict) else {}
        parse_time(self.sweep_at)

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {
            "format": "ledger-watch",
            "version": 1,
            "sweep_at": self.sweep_at,
            "dark_after_hours": self.dark_after_hours,
            "last_sweep": self.last_sweep,
            "snapshots": self._snapshots,
        }
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    # -- the schedule ----------------------------------------------------

    def set_sweep_at(self, text: str) -> None:
        parse_time(text)
        self.sweep_at = str(text).strip().zfill(5)
        self.save()

    def set_dark_after_hours(self, value) -> None:
        try:
            hours = int(str(value).strip())
        except (TypeError, ValueError):
            raise ValueError("The dark span is a whole number of hours (24 is the house's default).")
        if hours < 1:
            raise ValueError("The dark span is at least one hour.")
        self.dark_after_hours = hours
        self.save()

    def due(self, now: datetime.datetime | None = None) -> bool:
        """True when today's sweep time has come and today's sweep has not yet run."""
        now = now or _now()
        if self.last_sweep[:10] == now.date().isoformat():
            return False
        return now.time() >= parse_time(self.sweep_at)

    def mark_swept(self, now: datetime.datetime | None = None) -> None:
        now = now or _now()
        self.last_sweep = now.isoformat(timespec="minutes")
        self.save()

    # -- report on change only -------------------------------------------

    def observe(self, store: str, reading: dict, now: datetime.datetime | None = None) -> list[dict]:
        """Compare a fresh reading with the last snapshot; alert only on what changed."""
        now = now or _now()
        figures = reading.get("figures", {}) if isinstance(reading, dict) else {}
        pending = _pending_value(figures)
        gate = _figure_value(figures, "payout_gate")
        duplicates = _figure_value(figures, "duplicates")
        prices = _price_signature(reading.get("listings", []))
        health = reading.get("health")
        previous = self._snapshots.get(store)
        previous = previous if isinstance(previous, dict) else {}
        alerts: list[dict] = []

        before_pending = previous.get("pending")
        if isinstance(before_pending, (int, float)) and before_pending > 0 and pending == 0.0:
            alerts.append({
                "kind": "payout landed",
                "message": f"{store}: payout landed — pending went from ${before_pending:.2f} to $0.00",
            })
        before_gate = previous.get("gate")
        if isinstance(gate, str) and gate != NOT_READ and before_gate and gate != before_gate:
            alerts.append({
                "kind": "gate changed",
                "message": f"{store}: payout gate changed — {before_gate} → {gate}",
            })
        before_dupes = previous.get("duplicates")
        if (isinstance(duplicates, int) and not isinstance(duplicates, bool)
                and isinstance(before_dupes, int) and duplicates > before_dupes):
            alerts.append({
                "kind": "duplicate listing",
                "message": f"{store}: {duplicates} duplicate listing(s) flagged",
            })
        if prices and previous.get("prices") and prices != previous["prices"]:
            alerts.append({"kind": "price changed", "message": f"{store}: a listing's price changed"})

        last_good = previous.get("last_good")
        dark_reported = bool(previous.get("dark_reported"))
        if health is None:
            if isinstance(last_good, str) and last_good:
                try:
                    good_at = datetime.datetime.fromisoformat(last_good)
                except ValueError:
                    good_at = None
                if good_at and (now - good_at).total_seconds() >= self.dark_after_hours * 3600 and not dark_reported:
                    alerts.append({
                        "kind": "store dark",
                        "message": f"{store}: no readable data for {self.dark_after_hours} hour(s) — a store gone dark",
                    })
                    dark_reported = True
        else:
            last_good = now.isoformat(timespec="minutes")
            dark_reported = False

        self._snapshots[store] = {
            "pending": pending if pending is not None else before_pending,
            "gate": gate if isinstance(gate, str) else before_gate,
            "duplicates": duplicates if isinstance(duplicates, int) and not isinstance(duplicates, bool) else before_dupes,
            "prices": prices or previous.get("prices", ""),
            "health": health,
            "last_good": last_good if isinstance(last_good, str) and last_good else "",
            "dark_reported": dark_reported,
            "last_seen": now.isoformat(timespec="minutes"),
        }
        self.save()
        return alerts

    def snapshot(self, store: str) -> dict:
        row = self._snapshots.get(store)
        return dict(row) if isinstance(row, dict) else {}
