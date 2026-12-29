"""THE LEDGER HANDSHAKE — the bell: alerts and sounds for everything that moves.

Report on change only. The first sale on any store rings loud and names the
store, the item and the amount; every sale after rings softer.
"""

from __future__ import annotations

import datetime

FIRST_SALE = "first sale"
ALERT_KINDS = (
    "payout landed",
    "gate changed",
    "duplicate listing",
    "store dark",
    "price changed",
    "first sale",
    "sale",
)


class Bell:
    """Rings for the owner: keeps the alerts, and calls the sound."""

    def __init__(self, sound=None):
        self._sound = sound
        self._alerts: list[dict] = []

    def _ring(self, loud: bool) -> None:
        if callable(self._sound):
            self._sound(loud)

    def _add(self, kind: str, message: str) -> dict:
        alert = {
            "kind": kind,
            "message": message,
            "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self._alerts.append(alert)
        return dict(alert)

    def alert(self, kind: str, message: str) -> dict:
        """An alert for something that changed. Unknown kinds are refused."""
        if kind not in ALERT_KINDS:
            raise ValueError(f"Unknown alert kind: {kind!r}")
        self._ring(False)
        return self._add(kind, message)

    def sale(self, store: str, item: str, amount: float, first: bool) -> dict:
        """A sale rang the bell: loud for the first sale on a store, softer after."""
        message = f"{store}: {'FIRST SALE — ' if first else ''}{item} — ${float(amount):.2f}"
        self._ring(bool(first))
        return self._add(FIRST_SALE if first else "sale", message)

    def alerts(self) -> list[dict]:
        return [dict(alert) for alert in self._alerts]
