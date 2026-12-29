"""Tests for the Alerts log, code discipline, house statement and backup — counted and reported.

Run:  python3 tests/test_house.py
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import alerts  # noqa: E402
import backup  # noqa: E402
import book  # noqa: E402
import codes  # noqa: E402
import health  # noqa: E402
import statement  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402
import watch  # noqa: E402

DAY = datetime.date(2026, 12, 29)
STAMP = "2026-12-29 09:46"


class AlertsTests(unittest.TestCase):
    def test_alerts_are_saved_and_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.alerts.json")
            log = alerts.Alerts(path)
            log.add("first sale", "Gumroad", "Gumroad: FIRST SALE — Total Defrag — $5.00", "Gumroad API", at=STAMP)
            log.add("gate changed", "eBay", "eBay: payout gate changed — hold → open", "eBay API", at="2026-12-29 10:00")
            self.assertEqual(log.unread(), 2)
            rows = log.rows()
            self.assertEqual([row["kind"] for row in rows], ["gate changed", "first sale"])

            again = alerts.Alerts(path)
            self.assertEqual(len(again.rows()), 2)
            self.assertEqual(again.rows()[1]["message"], "Gumroad: FIRST SALE — Total Defrag — $5.00")
            self.assertEqual(again.rows()[1]["source"], "Gumroad API")

            again.mark_read(again.rows()[0]["id"])
            self.assertEqual(again.unread(), 1)
            again.mark_all_read()
            self.assertEqual(again.unread(), 0)
            again.clear()
            self.assertEqual(alerts.Alerts(path).rows(), [])

    def test_unknown_kind_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = alerts.Alerts(os.path.join(tmp, "a.json"))
            with self.assertRaises(ValueError):
                log.add("not a kind", "Gumroad", "something")


class CodeDisciplineTests(unittest.TestCase):
    def test_counts_reset_at_midnight_and_limit_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "handshake.codes.json")
            counter = codes.CodeDiscipline(path)
            self.assertEqual(counter.limit_for("microsoft.com"), codes.DEFAULT_DAILY_LIMIT)
            counter.set_limit("microsoft.com", 2)
            self.assertIsNone(counter.warning_for("microsoft.com"))
            counter.record_request("microsoft.com", when=DAY)
            self.assertEqual(counter.left("microsoft.com"), 1)
            self.assertIsNone(counter.warning_for("microsoft.com"))
            counter.record_request("microsoft.com", when=DAY)
            self.assertEqual(counter.left("microsoft.com"), 0)
            self.assertIn("daily limit of 2", counter.warning_for("microsoft.com"))
            tripped = counter.record_request("microsoft.com", when=DAY)
            self.assertTrue(tripped["tripped"])
            tomorrow = counter.record_request("microsoft.com", when=datetime.date(2026, 12, 30))
            self.assertEqual(tomorrow["count"], 1)
            self.assertFalse(tomorrow["tripped"])
            with self.assertRaises(ValueError):
                counter.set_limit("microsoft.com", 0)
            with self.assertRaises(ValueError):
                counter.set_limit("microsoft.com", 99)

    def test_code_road_named_before_a_code_is_asked(self) -> None:
        entry = {"site": "github.com", "username": "aarpotech1", "email": "rick@example.com",
                 "sign_in": "code by email", "linked_accounts": ""}
        road = codes.road_for(entry)
        self.assertIn("code by email", road)
        self.assertIn("rick@example.com", road)
        google = codes.road_for({"site": "itch.io", "sign_in": "Google", "linked_accounts": "through GitHub aarpoman1"})
        self.assertIn("signs in by Google", google)
        self.assertIn("through GitHub aarpoman1", google)


class StatementTests(unittest.TestCase):
    def test_statement_prints_every_figure_with_source_and_no_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry = stores.Stores(os.path.join(tmp, "stores.json"))
            registry.add("Gumroad")
            registry.add("eBay")
            registry.set_reading("Gumroad", {
                "read_at": STAMP,
                "source": "Gumroad API",
                "figures": {
                    "sales": {"value": 5.0, "source": "Gumroad API", "read_at": STAMP},
                    "payouts": {"value": 12.5, "source": "Gumroad API", "read_at": STAMP},
                    "payout_gate": {"value": "hold — tax form outstanding", "source": "Gumroad API", "read_at": STAMP},
                },
                "notes": [],
            })
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
            ledger.record("Gumroad", "tip jar", 20.0, 1.0, kind="donation", read_at="2026-12-29 10:00")
            ledger.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")

            text = statement.build(ledger, registry, "all time", today=DAY)
            self.assertIn("The house's money: $136.00", text)
            self.assertIn("| Sales | $5.00 |", text)
            self.assertIn("| Donations | $20.00 |", text)
            self.assertIn("| Pending payouts | $12.50 |", text)
            self.assertIn("| Owner-entered cash | $100.00 |", text)
            self.assertIn("Gumroad — read 2026-12-29 09:46 · source Gumroad API", text)
            self.assertIn("Sales: $5.00 — source Gumroad API, read 2026-12-29 09:46", text)
            self.assertIn("eBay: NOT READ", text)
            self.assertIn("hold — tax form outstanding", text)
            self.assertIn("| Cash App | $100.00 | 2026-12-29 11:00 |", text)
            self.assertIn("No password and no key is written in this statement.", text)
            self.assertEqual(statement.filename(DAY), "ledger-handshake-statement-2026-12-29.md")


class BackupTests(unittest.TestCase):
    def test_backup_seals_and_restores_the_whole_house(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = {
                "vault": os.path.join(tmp, "handshake.vault"),
                "book": os.path.join(tmp, "ledger.book.json"),
                "stores": os.path.join(tmp, "ledger.stores.json"),
                "watch": os.path.join(tmp, "ledger.watch.json"),
                "health": os.path.join(tmp, "handshake.health.json"),
                "alerts": os.path.join(tmp, "ledger.alerts.json"),
            }
            v = vault.Vault(source["vault"])
            v.create("master-password-1")
            entry = vault.blank_entry()
            entry.update({"site": "Gumroad", "username": "aarpotech1", "password": "gum-key-1"})
            v.add_entry(entry)
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, read_at="2026-12-29 09:00")
            book.save_book(ledger, source["book"])
            registry = stores.Stores(source["stores"])
            registry.add("Gumroad")
            w = watch.Watch(source["watch"])
            w.set_sweep_at("07:30")
            h = health.Health(source["health"])
            h.mark_rejected("github.com")
            log = alerts.Alerts(source["alerts"])
            log.add("first sale", "Gumroad", "Gumroad: FIRST SALE — Total Defrag — $5.00", "Gumroad API")

            archive = os.path.join(tmp, "house.handshake")
            backup.write_backup(archive, "master-password-1", backup.gather(source))
            raw = open(archive, "r", encoding="utf-8").read()
            self.assertNotIn("gum-key-1", raw)
            self.assertNotIn("Gumroad", raw)
            self.assertIn("ledger-handshake-backup", raw)

            target = {
                "vault": os.path.join(tmp, "new", "handshake.vault"),
                "book": os.path.join(tmp, "new", "ledger.book.json"),
                "stores": os.path.join(tmp, "new", "ledger.stores.json"),
                "watch": os.path.join(tmp, "new", "ledger.watch.json"),
                "health": os.path.join(tmp, "new", "handshake.health.json"),
                "alerts": os.path.join(tmp, "new", "ledger.alerts.json"),
            }
            summary = backup.restore(archive, "master-password-1", target)
            self.assertEqual(summary["written"], 6)
            self.assertEqual(summary["records"], 1)
            self.assertEqual(summary["stores"], 1)
            self.assertEqual(summary["rejected"], 1)
            self.assertEqual(summary["alerts"], 1)
            restored_vault = vault.Vault(target["vault"])
            restored_vault.open("master-password-1")
            self.assertEqual(restored_vault.entries[0]["password"], "gum-key-1")
            self.assertEqual(len(book.load_book(target["book"]).records()), 1)
            self.assertEqual(watch.Watch(target["watch"]).sweep_at, "07:30")
            self.assertTrue(health.Health(target["health"]).is_rejected("github.com"))
            self.assertEqual(len(alerts.Alerts(target["alerts"]).rows()), 1)

    def test_wrong_password_changes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = {key: os.path.join(tmp, f"src-{key}.json") for key in ("vault", "book", "stores", "watch", "health", "alerts")}
            target = {key: os.path.join(tmp, "out", f"{key}.json") for key in source}
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, read_at="2026-12-29 09:00")
            book.save_book(ledger, source["book"])
            archive = os.path.join(tmp, "house.handshake")
            backup.write_backup(archive, "master-password-1", backup.gather(source))
            with self.assertRaises(backup.BackupError):
                backup.restore(archive, "not-the-password", target)
            self.assertFalse(os.path.exists(target["book"]))
            with open(archive, "r", encoding="utf-8") as handle:
                envelope = json.load(handle)
            with self.assertRaises(backup.BackupError):
                backup.unseal("not-the-password", envelope)
            with self.assertRaises(backup.BackupError):
                backup.unseal("master-password-1", {"format": "something else"})


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for case in (AlertsTests, CodeDisciplineTests, StatementTests, BackupTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — house tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
