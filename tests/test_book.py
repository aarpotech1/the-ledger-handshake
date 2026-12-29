"""Tests for the merged half — counted and reported.

Run:  python3 tests/test_book.py
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bell  # noqa: E402
import book  # noqa: E402
import handshake_bridge  # noqa: E402
import health  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402
import wallet  # noqa: E402

DAY = datetime.date(2026, 12, 29)


class LedgerTests(unittest.TestCase):
    def _sample_book(self) -> book.Book:
        b = book.Book()
        b.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
        b.record("Gumroad", "tip jar", 20.0, 1.0, kind="donation", read_at="2026-12-29 10:00")
        b.record("eBay", "capacitor kit", 10.0, 1.3, kind="sale", read_at="2026-11-15 12:00")
        b.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")
        return b

    def test_sales_and_donations_kept_separate(self) -> None:
        t = wallet.totals(self._sample_book(), "all time", today=DAY)
        self.assertEqual(t["sales"], 15.0)
        self.assertEqual(t["donations"], 20.0)
        self.assertEqual(t["fees"], 2.8)
        self.assertEqual(t["net"], 32.2)
        gumroad = [line for line in t["lines"] if line["store"] == "Gumroad"][0]
        self.assertEqual(gumroad["sales"], 5.0)
        self.assertEqual(gumroad["donations"], 20.0)

    def test_owner_entered_cash_in_its_own_row_and_total(self) -> None:
        t = wallet.totals(self._sample_book(), "all time", today=DAY)
        self.assertEqual(len(t["cash"]), 1)
        self.assertEqual(t["cash"][0]["source"], book.OWNER_ENTERED)
        self.assertEqual(t["cash_total"], 100.0)
        # Cash is not a sale and never mixed into the sales column.
        self.assertEqual(t["sales"], 15.0)
        self.assertEqual(t["one_total"], 132.2)

    def test_periods_cut_right(self) -> None:
        b = self._sample_book()
        today = wallet.totals(b, "today", today=DAY)
        self.assertEqual(today["sales"], 5.0)
        self.assertEqual(today["donations"], 20.0)
        self.assertEqual(len(today["lines"]), 1)
        month = wallet.totals(b, "this month", today=DAY)
        self.assertEqual(month["sales"], 5.0)
        self.assertEqual(month["cash_total"], 100.0)
        week = wallet.totals(b, "this week", today=DAY)
        self.assertEqual(week["sales"], 5.0)
        old = wallet.totals(b, "all time", today=DAY)
        self.assertEqual(old["sales"], 15.0)

    def test_book_error_on_bad_record(self) -> None:
        b = book.Book()
        with self.assertRaises(book.BookError):
            b.record("", "x", 1.0)
        with self.assertRaises(book.BookError):
            b.record("Gumroad", "x", 1.0, kind="gift")
        with self.assertRaises(book.BookError):
            b.record("Gumroad", "x", -3)

    def test_book_saves_and_loads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.book.json")
            book.save_book(self._sample_book(), path)
            loaded = book.load_book(path)
            self.assertEqual(len(loaded.records()), 3)
            self.assertEqual(len(loaded.cash()), 1)
            self.assertEqual(loaded.records()[0]["net"], 4.5)

    def test_zero_counted_as_zero(self) -> None:
        b = book.Book()
        t = wallet.totals(b, "all time", today=DAY)
        self.assertEqual(t["sales"], 0.0)
        self.assertEqual(t["donations"], 0.0)
        self.assertEqual(t["one_total"], 0.0)

    def test_first_sale_bell_rings_loud(self) -> None:
        rung: list[bool] = []
        b = bell.Bell(rung.append)
        first = b.sale("Gumroad", "Total Defrag (PDF)", 5.0, True)
        second = b.sale("Gumroad", "Total Defrag (PDF)", 5.0, False)
        self.assertEqual(rung, [True, False])
        self.assertEqual(first["kind"], "first sale")
        self.assertEqual(second["kind"], "sale")
        self.assertIn("FIRST SALE", first["message"])
        with self.assertRaises(ValueError):
            b.alert("not a kind", "x")

    def test_store_flags_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            s = stores.Stores(os.path.join(tmp, "ledger.stores.json"))
            s.add("Gumroad")
            self.assertEqual(stores.flag_of(s.get("Gumroad")), stores.NOT_READ)
            s.set_health("Gumroad", False, "one form field outstanding", stores.OWNER_ENTERED)
            self.assertEqual(stores.flag_of(s.get("Gumroad")), stores.CANNOT_SELL)
            dups = s.set_listings(
                "Gumroad",
                [{"name": "Total Defrag (PDF)", "price": 5}, {"name": "Total Defrag (PDF)", "price": 5}],
                "Gumroad API",
            )
            self.assertEqual(dups, ["total defrag (pdf)"])
            with self.assertRaises(stores.RateLimited):
                stores.check_rate_limit("Gumroad", 429)
            stores.check_rate_limit("Gumroad", 200)


class WeddingTests(unittest.TestCase):
    def test_bridge_asks_open_vault_and_keeps_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v = vault.Vault(os.path.join(tmp, "handshake.vault"))
            v.create("master-password-1")
            entry = vault.blank_entry()
            entry.update({"site": "Gumroad", "username": "aarpotech1", "password": "gum-key-1"})
            v.add_entry(entry)
            self.assertEqual(handshake_bridge.key_for(v, "gumroad"), "gum-key-1")
            v.seal()
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                handshake_bridge.key_for(v, "Gumroad")
            v.open("master-password-1")
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                handshake_bridge.key_for(v, "eBay")

    def test_stale_alarm_due_list_and_account_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            h = health.Health(os.path.join(tmp, "handshake.health.json"))
            entries = [
                {"site": "github.com", "username": "aarpotech1", "email": "rick@example.com",
                 "sign_in": "code by email", "linked_accounts": "", "last_verified": "2026-12-20"},
                {"site": "itch.io", "username": "aarpoman1", "email": "rick@example.com",
                 "sign_in": "Google", "linked_accounts": "signs in through GitHub aarpoman1",
                 "last_verified": "2024-01-01"},
            ]
            h.mark_rejected("github.com")
            self.assertTrue(h.is_rejected("GitHub.com"))
            self.assertEqual(len(h.stale_entries(entries)), 1)
            self.assertEqual([e["site"] for e in h.due_for_test(entries, today=DAY)], ["itch.io"])
            text = health.account_map_text(entries)
            self.assertIn("rick@example.com", text)
            self.assertIn("github.com — aarpotech1 — signs in: code by email", text)
            h.clear_rejected("github.com")
            self.assertEqual(h.stale_entries(entries), [])


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(LedgerTests))
    suite.addTests(loader.loadTestsFromTestCase(WeddingTests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — merged tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
