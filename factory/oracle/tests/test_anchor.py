"""The anchor authority: the one key that is not inside the run directory.

`fixtures/.anchor_authority/hmac_key.json` existed and no module read it, so the
anchor receipt in each run was decoration and `identity.anchored` was a boolean
the verdict wrote about itself. `anchor.py` is the reader: it verifies the run's
anchor receipt and every verdict's signature against key material the producer
does not hold.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import anchor, contract  # noqa: E402
from factory.oracle.tests import support  # noqa: E402

GENUINE = support.FIXTURES / "genuine_run"
FORGED = support.FIXTURES / "forged_run"
FABRICATED = support.FIXTURES / "fabricated_run"


class TheAuthority(unittest.TestCase):
    def test_the_fixture_authority_loads(self):
        authority = support.AUTHORITY
        self.assertEqual(len(authority.key), 32)
        self.assertIn("anchor-authority", authority.signer_id)

    def test_a_missing_authority_is_none_not_a_guess(self):
        self.assertIsNone(anchor.load_authority(Path("/does/not/exist/hmac_key.json")))

    def test_a_malformed_key_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hmac_key.json"
            path.write_text(json.dumps({"kind": "no key here"}), encoding="utf-8")
            with self.assertRaises(anchor.AuthorityError):
                anchor.load_authority(path)

    def test_sign_and_verify_round_trip(self):
        body = {"oracle": "adversarial", "verdict": "pass"}
        signature = support.AUTHORITY.sign(body)
        self.assertTrue(signature.startswith("hmac-sha256:"))
        self.assertTrue(support.AUTHORITY.verify(body, signature))

    def test_a_different_key_does_not_verify(self):
        body = {"oracle": "adversarial", "verdict": "pass"}
        signature = support.AUTHORITY.sign(body)
        other = anchor.Authority(key=b"\x01" * 32, signer_id="hmac:other")
        self.assertFalse(other.verify(body, signature))

    def test_a_verdict_edited_after_signing_does_not_verify(self):
        v = support.verdict()
        ok, _ = anchor.verify_verdict(v, support.AUTHORITY)
        self.assertTrue(ok)
        v["claims"] = []
        v["verdict"] = "pass"
        ok, reason = anchor.verify_verdict(v, support.AUTHORITY)
        self.assertFalse(ok)
        self.assertTrue(reason)


class VerdictVerification(unittest.TestCase):
    def test_every_way_of_passing_a_digest_off_as_a_signature_fails(self):
        v = support.verdict()
        body = {k: value for k, value in v.items() if k != "identity"}
        digest = contract.body_digest(v)
        for signature in (
            "sig:" + digest,
            digest,
            "sha256:" + digest,
            "digest-sha256:" + digest,
            "signed-ok",
            "verified",
            "",
        ):
            with self.subTest(signature=signature[:18]):
                candidate = dict(v, identity={
                    "signed_by": "canister:chain-key-v1",
                    "signature": signature,
                    "anchored": True,
                    "mode": "chain-signed",
                })
                ok, _reason = anchor.verify_verdict(candidate, support.AUTHORITY)
                self.assertFalse(ok, "%r verified as an identity" % signature)

    def test_a_verdict_claiming_to_be_unanchored_is_not_verified_as_anchored(self):
        v = support.verdict()
        v["identity"] = {"signed_by": "unanchored:no-chain-key",
                         "signature": support.AUTHORITY.sign(
                             {k: value for k, value in v.items() if k != "identity"}),
                         "anchored": False,
                         "mode": "digest-only"}
        ok, reason = anchor.verify_verdict(v, support.AUTHORITY)
        self.assertFalse(ok)
        self.assertIn("anchored", reason)

    def test_no_authority_means_no_verification(self):
        ok, reason = anchor.verify_verdict(support.verdict(), None)
        self.assertFalse(ok)
        self.assertIn("authority", reason)


class AnchorReceipts(unittest.TestCase):
    def test_the_genuine_receipt_verifies(self):
        receipt = anchor.read_receipt(GENUINE)
        self.assertIsNotNone(receipt)
        ok, reason = anchor.verify_receipt(receipt, support.AUTHORITY)
        self.assertTrue(ok, reason)
        self.assertEqual(receipt["seq"], 4)

    def test_a_tampered_subject_is_refused(self):
        receipt = json.loads(json.dumps(anchor.read_receipt(GENUINE)))
        receipt["subject"]["ledger_sha256"] = "0" * 64
        ok, reason = anchor.verify_receipt(receipt, support.AUTHORITY)
        self.assertFalse(ok)
        self.assertIn("signature", reason)

    def test_a_receipt_re_anchored_to_other_bytes_is_refused(self):
        receipt = json.loads(json.dumps(anchor.read_receipt(GENUINE)))
        receipt["ledger_head"] = "f" * 64
        ok, _ = anchor.verify_receipt(receipt, support.AUTHORITY)
        self.assertFalse(ok)

    def test_the_forged_run_is_really_anchored(self):
        """The forged fixture did its homework: its anchor is genuine."""
        ok, reason = anchor.verify_receipt(anchor.read_receipt(FORGED), support.AUTHORITY)
        self.assertTrue(ok, reason)

    def test_a_run_with_no_anchor_has_no_receipt(self):
        self.assertIsNone(anchor.read_receipt(FABRICATED))

    def test_the_receipt_is_checked_against_the_bytes_on_disk(self):
        receipt = anchor.read_receipt(GENUINE)
        ok, reason = anchor.verify_receipt_binding(receipt, GENUINE)
        self.assertTrue(ok, reason)
        copied = Path(tempfile.mkdtemp()) / "genuine_run"
        import shutil
        shutil.copytree(GENUINE, copied)
        (copied / "ledger.jsonl").write_text(
            (copied / "ledger.jsonl").read_text(encoding="utf-8") + "\n",
            encoding="utf-8",
        )
        ok, reason = anchor.verify_receipt_binding(receipt, copied)
        self.assertFalse(ok)
        self.assertIn("ledger", reason)


if __name__ == "__main__":
    unittest.main()
