"""Tests for the Gumroad reader — counted and reported, against a fake Gumroad.

Run:  python3 tests/test_gumroad.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import book  # noqa: E402
import gumroad  # noqa: E402
import handshake_bridge  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402


class FakeGumroad:
    """A Gumroad that answers what it is told, and remembers every question asked."""

    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, url: str):
        self.calls.append(url)
        path = url.split("/v2/")[1].split("?")[0]
        for name, answer in self.answers.items():
            if path.startswith(name):
                return answer(url) if callable(answer) else answer
        return 404, {"success": False}


def products_answer():
    return 200, {
        "success": True,
        "products": [
            {"name": "Total Defrag (PDF)", "price": 500, "views": 40},
            {"name": "Total Defrag (PDF)", "price": 500, "views": 10},
            {"name": "Ledger Cards", "price": 300, "views": 25},
        ],
    }


def sales_answer(url: str):
    if "page_key=page-2" in url:
        return 200, {
            "success": True,
            "sales": [
                {"product_name": "Total Defrag (PDF)", "price": 500, "gumroad_fee": 50,
                 "created_at": "2026-12-29T08:10:00Z"},
            ],
        }
    return 200, {
        "success": True,
        "next_page_key": "page-2",
        "sales": [
            {"product_name": "Ledger Cards", "price": 300, "gumroad_fee": 30,
             "created_at": "2026-12-29T07:00:00Z"},
            {"product_name": "Refunded thing", "price": 900, "gumroad_fee": 90,
             "created_at": "2026-12-28T07:00:00Z", "refunded": True},
        ],
    }


EMPTY = {
    "products": (200, {"success": True, "products": []}),
    "sales": (200, {"success": True, "sales": []}),
    "payouts": (404, {"success": False}),
}


class GumroadTests(unittest.TestCase):
    def test_full_reading_is_stamped_and_counted(self) -> None:
        fake = FakeGumroad({"products": products_answer(), "sales": sales_answer, "payouts": (404, {})})
        reading = gumroad.read("gum-key", get=fake, now="2026-12-29 09:46")
        figures = reading["figures"]
        self.assertEqual(figures["listings"]["value"], 3)
        self.assertEqual(figures["duplicates"]["value"], 1)
        self.assertEqual(reading["duplicates"], ["total defrag (pdf)"])
        self.assertEqual(figures["traffic"]["value"], 75)
        self.assertEqual(figures["sales"]["value"], 8.0)
        self.assertEqual(figures["fees"]["value"], 0.8)
        self.assertEqual(figures["net"]["value"], 7.2)
        self.assertEqual(figures["payouts"]["value"], stores.NOT_READ)
        self.assertIn("Gumroad dashboard", figures["payout_gate"]["value"])
        self.assertIs(reading["health"], True)
        self.assertEqual(len(reading["sales_rows"]), 2)
        for figure in figures.values():
            self.assertEqual(figure["source"], gumroad.SOURCE)
            self.assertEqual(figure["read_at"], "2026-12-29 09:46")
        # The key went in the query, and nothing more than the four reads was asked.
        self.assertTrue(all("access_token=gum-key" in url for url in fake.calls))
        self.assertEqual(len(fake.calls), 4)

    def test_store_that_cannot_sell_is_flagged(self) -> None:
        fake = FakeGumroad(EMPTY)
        reading = gumroad.read("gum-key", get=fake, now="2026-12-29 09:46")
        self.assertIs(reading["health"], False)
        self.assertIn("CANNOT SELL", reading["health_note"])
        self.assertEqual(reading["figures"]["listings"]["value"], 0)
        self.assertEqual(reading["figures"]["sales"]["value"], 0.0)
        self.assertEqual(reading["figures"]["traffic"]["value"], 0)

    def test_unread_figures_say_not_read(self) -> None:
        fake = FakeGumroad({
            "products": (401, {"success": False}),
            "sales": (401, {"success": False}),
            "payouts": (401, {"success": False}),
        })
        reading = gumroad.read("bad-key", get=fake, now="2026-12-29 09:46")
        for key in ("listings", "duplicates", "traffic", "sales", "fees", "net", "payouts"):
            self.assertEqual(reading["figures"][key]["value"], stores.NOT_READ)
        self.assertIsNone(reading["health"])
        self.assertEqual(reading["health_note"], stores.NOT_READ)
        self.assertTrue(any("401" in note for note in reading["notes"]))
        lines = "\n".join(gumroad.reading_lines(reading))
        self.assertIn("NOT READ", lines)
        self.assertIn("Gumroad API · read 2026-12-29 09:46", lines)

    def test_rate_limit_stops_dead(self) -> None:
        fake = FakeGumroad({"products": (429, {"success": False})})
        with self.assertRaises(stores.RateLimited):
            gumroad.read("gum-key", get=fake, now="2026-12-29 09:46")
        # Stopped dead: sales and payouts were never asked after the 429.
        self.assertEqual(len(fake.calls), 1)

    def test_unreachable_gumroad_says_not_read(self) -> None:
        def broken(url: str):
            raise gumroad.ReadFailed("Gumroad could not be reached: offline")

        reading = gumroad.read("gum-key", get=broken, now="2026-12-29 09:46")
        self.assertEqual(reading["figures"]["sales"]["value"], stores.NOT_READ)
        self.assertTrue(any("could not be reached" in note for note in reading["notes"]))

    def test_refresh_asks_the_vault_and_keeps_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v = vault.Vault(os.path.join(tmp, "handshake.vault"))
            v.create("master-password-1")
            self.assertEqual(gumroad.STORE.lower(), "gumroad")
            # Sealed vault: the Gumroad key cannot be had.
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                gumroad.refresh(v, stores.Stores(os.path.join(tmp, "s.json")),
                                book.Book(), get=FakeGumroad(EMPTY))
            entry = vault.blank_entry()
            entry.update({"site": "Gumroad", "username": "aarpotech1", "password": "gum-key"})
            v.add_entry(entry)

            registry = stores.Stores(os.path.join(tmp, "s.json"))
            ledger = book.Book()
            fake = FakeGumroad({"products": products_answer(), "sales": sales_answer, "payouts": (404, {})})
            result = gumroad.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:46")
            self.assertEqual(result["recorded"], 2)
            self.assertEqual(len(ledger.records()), 2)
            self.assertEqual(ledger.records()[0]["source"], gumroad.SOURCE)
            self.assertEqual(stores.flag_of(registry.get("Gumroad")), stores.CAN_SELL)
            self.assertEqual(registry.get("Gumroad")["reading"]["read_at"], "2026-12-29 09:46")
            # The key was used and kept nowhere: no record or store file carries it.
            for record in ledger.records():
                self.assertNotIn("gum-key", str(record))
            with open(registry.path, "r", encoding="utf-8") as handle:
                self.assertNotIn("gum-key", handle.read())
            # A second read records no sale twice.
            again = gumroad.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:50")
            self.assertEqual(again["recorded"], 0)
            self.assertEqual(len(ledger.records()), 2)


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(GumroadTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — Gumroad reader tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
