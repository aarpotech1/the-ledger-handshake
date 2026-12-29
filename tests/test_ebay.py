"""Tests for the eBay reader — counted and reported, against a fake eBay.

Run:  python3 tests/test_ebay.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import book  # noqa: E402
import ebay  # noqa: E402
import handshake_bridge  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402


class FakeEbay:
    """An eBay that answers what it is told, and remembers every question asked."""

    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, url: str):
        self.calls.append(url)
        for name, answer in self.answers.items():
            if name in url:
                return answer(url) if callable(answer) else answer
        return 404, {"errors": []}


ITEMS = (200, {
    "inventoryItems": [
        {"sku": "sku-1", "product": {"title": "Capacitor Kit"},
         "offers": [{"price": {"value": "10.00"}}], "views": 30},
        {"sku": "sku-2", "product": {"title": "Capacitor Kit"},
         "offers": [{"price": {"value": "10.00"}}], "views": 5},
    ],
})

ORDERS = (200, {
    "orders": [{
        "orderId": "1-1",
        "creationDate": "2026-12-29T08:30:00Z",
        "pricingSummary": {"totalMarketplaceFee": {"value": "1.30"}, "total": {"value": "10.00"}},
        "lineItems": [{"title": "Capacitor Kit", "lineItemCost": {"value": "10.00"}}],
    }],
})

EMPTY = {
    "inventory_item": (200, {"inventoryItems": []}),
    "fulfillment/v1/order": (200, {"orders": []}),
    "finances/v1/payout": (200, {"payouts": []}),
}


class EbayTests(unittest.TestCase):
    def test_full_reading_is_stamped_and_counted(self) -> None:
        fake = FakeEbay({"inventory_item": ITEMS, "fulfillment/v1/order": ORDERS, "finances/v1/payout": (404, {})})
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        figures = reading["figures"]
        self.assertEqual(figures["listings"]["value"], 2)
        self.assertEqual(figures["duplicates"]["value"], 1)
        self.assertEqual(reading["duplicates"], ["capacitor kit"])
        self.assertEqual(figures["traffic"]["value"], 35)
        self.assertEqual(figures["sales"]["value"], 10.0)
        self.assertEqual(figures["fees"]["value"], 1.3)
        self.assertEqual(figures["net"]["value"], 8.7)
        self.assertEqual(figures["payouts"]["value"], stores.NOT_READ)
        self.assertIn("Seller Hub", figures["payout_gate"]["value"])
        self.assertIs(reading["health"], True)
        self.assertEqual(len(reading["sales_rows"]), 1)
        self.assertEqual(reading["sales_rows"][0]["read_at"], "2026-12-29 08:30")
        for figure in figures.values():
            self.assertEqual(figure["source"], ebay.SOURCE)
            self.assertEqual(figure["read_at"], "2026-12-29 09:46")
        self.assertEqual(len(fake.calls), 3)

    def test_store_that_cannot_sell_is_flagged(self) -> None:
        fake = FakeEbay(EMPTY)
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertIs(reading["health"], False)
        self.assertIn("CANNOT SELL", reading["health_note"])
        self.assertEqual(reading["figures"]["listings"]["value"], 0)
        self.assertEqual(reading["figures"]["sales"]["value"], 0.0)
        self.assertEqual(reading["figures"]["payouts"]["value"], 0.0)
        self.assertIn("no gate named", reading["figures"]["payout_gate"]["value"])

    def test_pending_payout_gate_named(self) -> None:
        fake = FakeEbay({
            "inventory_item": ITEMS,
            "fulfillment/v1/order": ORDERS,
            "finances/v1/payout": (200, {"payouts": [
                {"amount": {"value": "25.00"}, "payoutStatus": "PENDING"},
                {"amount": {"value": "10.00"}, "payoutStatus": "SUCCEEDED"},
            ]}),
        })
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertEqual(reading["figures"]["payouts"]["value"], 25.0)
        self.assertIn("payout status PENDING", reading["figures"]["payout_gate"]["value"])

    def test_unread_figures_say_not_read(self) -> None:
        fake = FakeEbay({
            "inventory_item": (403, {"errors": []}),
            "fulfillment/v1/order": (403, {"errors": []}),
            "finances/v1/payout": (403, {"errors": []}),
        })
        reading = ebay.read("bad-token", get=fake, now="2026-12-29 09:46")
        for key in ("listings", "duplicates", "traffic", "sales", "fees", "net", "payouts"):
            self.assertEqual(reading["figures"][key]["value"], stores.NOT_READ)
        self.assertIsNone(reading["health"])
        self.assertTrue(any("403" in note for note in reading["notes"]))
        lines = "\n".join(ebay.reading_lines(reading))
        self.assertIn("NOT READ", lines)
        self.assertIn("eBay API · read 2026-12-29 09:46", lines)

    def test_rate_limit_stops_dead(self) -> None:
        fake = FakeEbay({"inventory_item": (429, {"errors": []})})
        with self.assertRaises(stores.RateLimited):
            ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertEqual(len(fake.calls), 1)

    def test_refresh_asks_the_vault_and_keeps_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v = vault.Vault(os.path.join(tmp, "handshake.vault"))
            v.create("master-password-1")
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                ebay.refresh(v, stores.Stores(os.path.join(tmp, "s.json")), book.Book(), get=FakeEbay(EMPTY))
            entry = vault.blank_entry()
            entry.update({"site": "eBay", "username": "aarpotech1", "password": "ebay-token-1"})
            v.add_entry(entry)

            registry = stores.Stores(os.path.join(tmp, "s.json"))
            ledger = book.Book()
            fake = FakeEbay({"inventory_item": ITEMS, "fulfillment/v1/order": ORDERS, "finances/v1/payout": (404, {})})
            result = ebay.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:46")
            self.assertEqual(result["recorded"], 1)
            self.assertEqual(len(result["new_sales"]), 1)
            self.assertEqual(ledger.records()[0]["store"], "eBay")
            self.assertEqual(ledger.records()[0]["source"], ebay.SOURCE)
            self.assertEqual(stores.flag_of(registry.get("eBay")), stores.CAN_SELL)
            self.assertEqual(registry.get("eBay")["reading"]["read_at"], "2026-12-29 09:46")
            for record in ledger.records():
                self.assertNotIn("ebay-token-1", str(record))
            with open(registry.path, "r", encoding="utf-8") as handle:
                self.assertNotIn("ebay-token-1", handle.read())
            again = ebay.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:50")
            self.assertEqual(again["recorded"], 0)
            self.assertEqual(len(ledger.records()), 1)


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(EbayTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — eBay reader tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
