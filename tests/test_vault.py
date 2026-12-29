"""Tests for the Vault — counted and reported.

Run:  python3 tests/test_vault.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import vault  # noqa: E402


class VaultTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "handshake.vault")
        self.v = vault.Vault(self.path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _sample(self, site: str = "github.com", username: str = "aarpotech1") -> dict:
        entry = vault.blank_entry()
        entry.update(
            {
                "site": site,
                "username": username,
                "password": "s3cret-pass",
                "email": "rick@example.com",
                "sign_in": "code by email",
                "linked_accounts": "itch.io signs in through GitHub aarpoman1",
                "last_verified": "2026-12-29",
                "notes": "the real one",
            }
        )
        return entry

    # -- open, seal, wrong key refused ----------------------------------

    def test_open_reopens_saved_entries(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        self.v.add_entry(self._sample("itch.io", "aarpoman1"))
        self.v.seal()

        reopened = vault.Vault(self.path)
        reopened.open("master-password-1")
        self.assertTrue(reopened.is_open)
        self.assertEqual(len(reopened.entries), 2)
        self.assertEqual(reopened.entries[0]["site"], "github.com")
        self.assertEqual(reopened.entries[1]["username"], "aarpoman1")

    def test_seal_closes_vault(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        self.v.seal()
        self.assertFalse(self.v.is_open)
        self.assertEqual(self.v.entries, [])
        with self.assertRaises(vault.VaultError):
            self.v.add_entry(self._sample("example.com", "someone"))
        # Sealing writes nothing: the file is unchanged after the seal.
        before = open(self.path, "rb").read()
        self.v.seal()
        self.assertEqual(open(self.path, "rb").read(), before)

    def test_wrong_master_password_refused(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        self.v.seal()

        reopened = vault.Vault(self.path)
        with self.assertRaises(vault.WrongMasterPassword):
            reopened.open("not-the-password")
        # No partial load: still sealed, no entries showing.
        self.assertFalse(reopened.is_open)
        self.assertEqual(reopened.entries, [])
        # The right password still opens it.
        reopened.open("master-password-1")
        self.assertTrue(reopened.is_open)
        self.assertEqual(len(reopened.entries), 1)

    def test_master_password_never_stored(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        raw = open(self.path, "r", encoding="utf-8").read()
        self.assertNotIn("master-password-1", raw)
        self.assertNotIn("s3cret-pass", raw)
        self.assertNotIn("github.com", raw)
        self.assertNotIn("aarpotech1", raw)

    def test_ciphertext_not_plaintext(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        envelope = json.loads(open(self.path, "r", encoding="utf-8").read())
        self.assertEqual(envelope["cipher"], "aes-256-gcm")
        self.assertEqual(envelope["kdf"]["name"], "pbkdf2-hmac-sha256")
        self.assertTrue(envelope["nonce"])
        self.assertTrue(envelope["ciphertext"])

    def test_each_save_uses_fresh_nonce(self) -> None:
        self.v.create("master-password-1")
        first = json.loads(open(self.path, "r", encoding="utf-8").read())["nonce"]
        self.v.save()
        second = json.loads(open(self.path, "r", encoding="utf-8").read())["nonce"]
        self.assertNotEqual(first, second)

    def test_create_refuses_existing_vault(self) -> None:
        self.v.create("master-password-1")
        with self.assertRaises(vault.VaultError):
            self.v.create("another-password")

    def test_corrupt_file_reported(self) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("this is not a vault")
        with self.assertRaises(vault.VaultCorrupt):
            self.v.open("master-password-1")

    # -- entries ---------------------------------------------------------

    def test_entry_holds_all_fields(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        self.v.seal()
        reopened = vault.Vault(self.path)
        reopened.open("master-password-1")
        entry = reopened.entries[0]
        for field in vault.ENTRY_FIELDS:
            self.assertIn(field, entry)
        self.assertEqual(entry["site"], "github.com")
        self.assertEqual(entry["username"], "aarpotech1")
        self.assertEqual(entry["password"], "s3cret-pass")
        self.assertEqual(entry["email"], "rick@example.com")
        self.assertEqual(entry["sign_in"], "code by email")
        self.assertEqual(entry["linked_accounts"], "itch.io signs in through GitHub aarpoman1")
        self.assertEqual(entry["last_verified"], "2026-12-29")
        self.assertEqual(entry["notes"], "the real one")

    def test_update_and_delete_entry_persist(self) -> None:
        self.v.create("master-password-1")
        index_a = self.v.add_entry(self._sample())
        self.v.add_entry(self._sample("microsoft.com", "rick@example.com"))

        updated = self._sample()
        updated["password"] = "new-password"
        self.v.update_entry(index_a, updated)
        self.v.seal()

        reopened = vault.Vault(self.path)
        reopened.open("master-password-1")
        self.assertEqual(reopened.entries[0]["password"], "new-password")
        reopened.delete_entry(1)
        reopened.seal()

        again = vault.Vault(self.path)
        again.open("master-password-1")
        self.assertEqual(len(again.entries), 1)
        self.assertEqual(again.entries[0]["site"], "github.com")

    def test_new_entry_sign_in_options(self) -> None:
        self.assertEqual(
            vault.SIGN_IN_OPTIONS,
            ["password", "Google", "code by email", "code by text", "passkey", "app approval"],
        )
        entry = vault.blank_entry()
        self.assertEqual(entry["sign_in"], "password")
        self.assertEqual(entry["last_verified"], vault.today())

    def test_mutations_refused_while_sealed(self) -> None:
        self.v.create("master-password-1")
        self.v.add_entry(self._sample())
        self.v.seal()
        with self.assertRaises(vault.VaultError):
            self.v.update_entry(0, self._sample())
        with self.assertRaises(vault.VaultError):
            self.v.delete_entry(0)
        with self.assertRaises(vault.VaultError):
            self.v.save()


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(VaultTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE HANDSHAKE — Vault tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
