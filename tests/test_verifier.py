"""Tests for the Verifier's second gate — counted and reported.

Run:  python3 tests/test_verifier.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import vault  # noqa: E402
import verifier  # noqa: E402


class VerifierTests(unittest.TestCase):
    MASTER = "master-password-1"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "handshake.vault")
        self.v = vault.Vault(self.path)
        self.v.create(self.MASTER)
        self.ver = verifier.Verifier(self.v)
        self.ver.set_security_questions([("What street did you grow up on?", "Maple")])

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _reopen(self) -> tuple[vault.Vault, verifier.Verifier]:
        self.v.seal()
        fresh = vault.Vault(self.path)
        return fresh, verifier.Verifier(fresh)

    # -- gate set --------------------------------------------------------

    def test_gate_set_only_from_inside_open_vault(self) -> None:
        sealed = vault.Vault(self.path)
        sealed_verifier = verifier.Verifier(sealed)
        self.assertFalse(sealed.is_open)
        with self.assertRaises(verifier.VerifierError):
            sealed_verifier.set_security_questions([("Q?", "A")])
        with self.assertRaises(verifier.VerifierError):
            sealed_verifier.set_one_time_codes(["alpha-1"])
        with self.assertRaises(verifier.VerifierError):
            sealed_verifier.set_local_code("123456")
        with self.assertRaises(verifier.VerifierError):
            sealed_verifier.remove_gate()
        # The gate was not touched by the sealed attempts.
        self.v.seal()
        fresh = vault.Vault(self.path)
        fresh.open(self.MASTER)
        self.assertEqual(verifier.Verifier(fresh).gate_type(), "security")

    def test_gate_survives_seal_and_reopen(self) -> None:
        fresh, fv = self._reopen()
        challenge = fv.begin(self.MASTER)
        self.assertEqual(challenge["type"], "security")
        self.assertEqual(challenge["questions"], ["What street did you grow up on?"])
        self.assertFalse(fresh.is_open)
        self.assertTrue(fv.verify(["maple"]))
        self.assertTrue(fresh.is_open)

    def test_gate_secrets_not_in_plain_text(self) -> None:
        codes_vault = vault.Vault(os.path.join(self._tmp.name, "codes.vault"))
        codes_vault.create(self.MASTER)
        cv = verifier.Verifier(codes_vault)
        cv.set_one_time_codes(["alpha-one", "bravo-two"])
        # On disk, the whole file is encrypted; the payload itself holds hashes only.
        raw = open(codes_vault.path, "r", encoding="utf-8").read()
        self.assertNotIn("alpha-one", raw)
        self.assertNotIn("bravo-two", raw)
        state = codes_vault.decrypt(self.MASTER)
        payload = json.dumps(state["verifier"])
        self.assertNotIn("alpha-one", payload)
        self.assertNotIn("bravo-two", payload)
        self.assertNotIn("maple", json.dumps(self.v.decrypt(self.MASTER)["verifier"]))

    def test_bad_gate_input_refused(self) -> None:
        with self.assertRaises(verifier.VerifierError):
            self.ver.set_security_questions([("Question?", "")])
        with self.assertRaises(verifier.VerifierError):
            self.ver.set_security_questions([])
        with self.assertRaises(verifier.VerifierError):
            self.ver.set_one_time_codes(["same-code", "SAME-CODE"])
        with self.assertRaises(verifier.VerifierError):
            self.ver.set_one_time_codes(["   "])
        with self.assertRaises(verifier.VerifierError):
            self.ver.set_local_code("  ")
        # The gate already set is still in place after the refused changes.
        self.assertEqual(self.ver.gate_type(), "security")

    # -- gate asked before the vault opens, wrong gate refused -----------

    def test_master_password_alone_is_not_enough(self) -> None:
        fresh, fv = self._reopen()
        challenge = fv.begin(self.MASTER)
        self.assertIsNotNone(challenge)
        self.assertFalse(fresh.is_open)
        self.assertEqual(fresh.entries, [])
        self.assertTrue(fv.awaiting_gate)

    def test_wrong_gate_answer_refused_without_opening(self) -> None:
        fresh, fv = self._reopen()
        fv.begin(self.MASTER)
        self.assertFalse(fv.verify(["wrong street"]))
        self.assertFalse(fresh.is_open)
        self.assertTrue(fv.awaiting_gate)
        self.assertFalse(fv.verify([""]))
        self.assertFalse(fresh.is_open)
        # The right answer still works after refusals.
        self.assertTrue(fv.verify(["Maple"]))
        self.assertTrue(fresh.is_open)

    def test_security_gate_needs_every_answer(self) -> None:
        self.ver.set_security_questions(
            [("First pet?", "Rex"), ("First car?", "Truck")]
        )
        fresh, fv = self._reopen()
        fv.begin(self.MASTER)
        self.assertFalse(fv.verify(["Rex", "Bicycle"]))
        self.assertFalse(fresh.is_open)
        self.assertFalse(fv.verify(["Rex"]))
        self.assertFalse(fresh.is_open)
        self.assertTrue(fv.verify(["Rex", "Truck"]))
        self.assertTrue(fresh.is_open)

    def test_wrong_master_password_leaves_gate_unasked(self) -> None:
        fresh, fv = self._reopen()
        with self.assertRaises(vault.WrongMasterPassword):
            fv.begin("not-the-master-password")
        self.assertFalse(fresh.is_open)
        self.assertFalse(fv.awaiting_gate)
        with self.assertRaises(verifier.VerifierError):
            fv.verify(["Maple"])

    def test_cancel_keeps_vault_sealed(self) -> None:
        fresh, fv = self._reopen()
        fv.begin(self.MASTER)
        fv.cancel()
        self.assertFalse(fresh.is_open)
        self.assertFalse(fv.awaiting_gate)
        with self.assertRaises(verifier.VerifierError):
            fv.verify(["Maple"])

    # -- one-time code list and local confirm code -----------------------

    def test_one_time_code_gate_uses_each_code_once(self) -> None:
        self.ver.set_one_time_codes(["alpha-one", "Bravo-Two"])
        fresh, fv = self._reopen()
        challenge = fv.begin(self.MASTER)
        self.assertEqual(challenge, {"type": "codes"})
        self.assertFalse(fv.verify("charlie-three"))
        self.assertFalse(fresh.is_open)
        self.assertTrue(fv.verify("alpha-one"))
        self.assertTrue(fresh.is_open)
        # The used code is spent: after sealing, the same code is refused.
        fresh.seal()
        second = verifier.Verifier(fresh)
        self.assertEqual(second.begin(self.MASTER), {"type": "codes"})
        self.assertFalse(second.verify("ALPHA-ONE"))
        self.assertFalse(fresh.is_open)
        # The other code still opens the vault, case-insensitively.
        self.assertTrue(second.verify("bravo-two"))
        self.assertTrue(fresh.is_open)

    def test_code_gate_description_counts_remaining(self) -> None:
        self.ver.set_one_time_codes(["one", "two", "three"])
        self.assertIn("3 left of 3", self.ver.description())
        self.v.seal()
        fresh, fv = self._reopen()
        fv.begin(self.MASTER)
        self.assertTrue(fv.verify("one"))
        self.assertIn("2 left of 3", fv.description())

    def test_local_confirm_code_gate(self) -> None:
        self.ver.set_local_code("123456")
        fresh, fv = self._reopen()
        challenge = fv.begin(self.MASTER)
        self.assertEqual(challenge, {"type": "local"})
        self.assertFalse(fv.verify("000000"))
        self.assertFalse(fresh.is_open)
        self.assertTrue(fv.verify("123456"))
        self.assertTrue(fresh.is_open)

    def test_remove_gate_restores_master_password_only(self) -> None:
        self.ver.remove_gate()
        self.assertEqual(self.ver.gate_type(), None)
        self.assertFalse(self.ver.has_gate())
        fresh, fv = self._reopen()
        self.assertIsNone(fv.begin(self.MASTER))
        self.assertTrue(fresh.is_open)
        self.assertFalse(fv.awaiting_gate)

    def test_no_gate_opens_directly(self) -> None:
        plain = vault.Vault(os.path.join(self._tmp.name, "plain.vault"))
        plain.create(self.MASTER)
        fv = verifier.Verifier(plain)
        plain.seal()
        self.assertIsNone(fv.begin(self.MASTER))
        self.assertTrue(plain.is_open)


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(VerifierTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE HANDSHAKE — Verifier tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
