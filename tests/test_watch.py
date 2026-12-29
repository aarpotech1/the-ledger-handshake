"""Tests for the Watch and the wallet's pending payouts — counted and reported.

Run:  python3 tests/test_watch.py
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import book  # noqa: E402
import stores  # noqa: E402
import wallet  # noqa: E402
import watch  # noqa: E402

DAY = datetime.date(2026, 12, 29)
STAMP = "2026-12-29 09:46"


def reading(health=True, pending=0.0, gate="no gate named — pending payouts stand open",
            duplicates=0, listings=None):
    return {
        "store": "Gumroad",
        "source": "Gumroad API",
        "read_at": STAMP,
        "figures": {
            "payouts": {"value": pending, "source": "Gumroad API", "read_at": STAMP},
            "payout_gate": {"value": gate, "source": "Gumroad API", "read_at": STAMP},
            "duplicates": {"value": duplicates, "source": "Gumroad API", "read_at": STAMP},
        },
        "listings": listings if listings is not None else [{"name": "Total Defrag (PDF)", "price": 5.0}],
        "health": health,
        "health_note": "checkout readable" if health else ("not read" if health is None else "cannot sell"),
        "notes": [],
    }


class WatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "ledger.watch.json")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_schedule_defaults_to_0846_and_fires_once_a_day(self) -> None:
        w = watch.Watch(self.path)
        self.assertEqual(w.sweep_at, "08:46")
        self.assertEqual(w.dark_after_hours, 24)
        morning = datetime.datetime(2026, 12, 29, 8, 46)
        self.assertFalse(w.due(datetime.datetime(2026, 12, 29, 8, 45)))
        self.assertTrue(w.due(morning))
        w.mark_swept(morning)
        self.assertFalse(w.due(datetime.datetime(2026, 12, 29, 9, 0)))
        self.assertTrue(w.due(datetime.datetime(2026, 12, 30, 8, 46)))

    def test_owner_sets_the_schedule_and_the_dark_span(self) -> None:
        w = watch.Watch(self.path)
        w.set_sweep_at("07:30")
        w.set_dark_after_hours("12")
        again = watch.Watch(self.path)
        self.assertEqual(again.sweep_at, "07:30")
        self.assertEqual(again.dark_after_hours, 12)
        with self.assertRaises(ValueError):
            w.set_sweep_at("25:99")
        with self.assertRaises(ValueError):
            w.set_sweep_at("morning")
        with self.assertRaises(ValueError):
            w.set_dark_after_hours("0")
        with self.assertRaises(ValueError):
            w.set_dark_after_hours("many")

    def test_reports_on_change_only(self) -> None:
        w = watch.Watch(self.path)
        now = datetime.datetime(2026, 12, 29, 9, 46)
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])

        gate_alerts = w.observe("Gumroad", reading(pending=5.0, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in gate_alerts], ["gate changed"])

        landed = w.observe("Gumroad", reading(pending=0.0, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in landed], ["payout landed"])
        self.assertIn("$5.00", landed[0]["message"])

        dupes = w.observe("Gumroad", reading(duplicates=2, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in dupes], ["duplicate listing"])

        moved = w.observe(
            "Gumroad",
            reading(duplicates=2, gate="hold — tax form outstanding", listings=[{"name": "Total Defrag (PDF)", "price": 7.0}]),
            now=now,
        )
        self.assertEqual([a["kind"] for a in moved], ["price changed"])

    def test_store_dark_after_the_span_once(self) -> None:
        w = watch.Watch(self.path)
        w.set_dark_after_hours("12")
        now = datetime.datetime(2026, 12, 29, 9, 46)
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])
        dark = w.observe("Gumroad", reading(health=None), now=now + datetime.timedelta(hours=13))
        self.assertEqual([a["kind"] for a in dark], ["store dark"])
        again = w.observe("Gumroad", reading(health=None), now=now + datetime.timedelta(hours=14))
        self.assertEqual(again, [])
        back = w.observe("Gumroad", reading(), now=now + datetime.timedelta(hours=15))
        self.assertEqual(back, [])

    def test_wallet_rolls_pending_payouts_into_one_total(self) -> None:
        registry = stores.Stores(os.path.join(self._tmp.name, "ledger.stores.json"))
        registry.add("Gumroad")
        registry.set_reading("Gumroad", {
            "read_at": STAMP,
            "source": "Gumroad API",
            "figures": {
                "payouts": {"value": 12.5, "source": "Gumroad API", "read_at": STAMP},
                "payout_gate": {"value": "hold — tax form outstanding", "source": "Gumroad API", "read_at": STAMP},
            },
            "notes": [],
        })
        ledger = book.Book()
        ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
        ledger.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")

        without = wallet.totals(ledger, "all time", today=DAY)
        self.assertEqual(without["pending_payouts"], 0.0)
        self.assertEqual(without["one_total"], 104.5)

        data = wallet.totals(ledger, "all time", today=DAY, stores_reg=registry)
        self.assertEqual(data["pending_payouts"], 12.5)
        self.assertEqual(data["net"], 4.5)
        self.assertEqual(data["one_total"], 117.0)
        line = [item for item in data["lines"] if item["store"] == "Gumroad"][0]
        self.assertEqual(line["pending"], 12.5)
        row = data["pending_rows"][0]
        self.assertEqual(row["source"], "Gumroad API")
        self.assertEqual(row["read_at"], STAMP)
        self.assertEqual(row["gate"], "hold — tax form outstanding")


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(WatchTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — Watch and wallet tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
