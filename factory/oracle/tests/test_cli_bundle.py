"""The verdict bundle: nothing ever wrote a verdict, so nothing could be edited.

No module in `factory/oracle/` contained a write call. Verdicts lived in memory,
so "the panel decided" was a claim about a process that had already exited, and
a reviewer who wanted a record wrote one by hand.

`cli.py` writes a signed bundle beside the run: every verdict, every oracle
identity, the hashes of the reviewed manifest and ledger, the composition and any
waiver grant. The bundle is HMAC-anchored with the anchor authority key, so an
edited verdict inside a written bundle fails verification at rest â€” not only at
the moment it was produced.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import anchor, cli  # noqa: E402
from factory.oracle.tests import support  # noqa: E402

FIXTURES = support.FIXTURES
GENUINE = FIXTURES / "genuine_run"
FORGED = FIXTURES / "forged_run"
GENUINE_RUN_ID = "GAOT-ORACLE-20261027-0002"
JUDGE_ARGS = ["--judge", "anthropic:claude-sonnet-4-5",
              "--judge-callable", "factory.oracle.tests.support:honest_judge"]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class BundleIsWritten(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / "bundle"

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, run=GENUINE):
        return cli.main([str(support.evidence_copy(run)), "--out", str(self.out)] + JUDGE_ARGS)

    def bundle(self):
        return json.loads((self.out / cli.BUNDLE_NAME).read_text(encoding="utf-8"))

    def test_cli_writes_a_bundle_and_an_anchor(self):
        code = self.write()
        self.assertEqual(code, 0)
        self.assertTrue((self.out / cli.BUNDLE_NAME).is_file())
        self.assertTrue((self.out / cli.ANCHOR_NAME).is_file())
        bundle = self.bundle()
        self.assertEqual(bundle["run_id"], GENUINE_RUN_ID)
        self.assertEqual(bundle["decision"], "pass")
        self.assertTrue(bundle["admitted"])
        self.assertEqual(len(bundle["verdicts"]), 4)
        for verdict in bundle["verdicts"]:
            self.assertTrue(verdict["identity"]["anchored"])
            self.assertIn("signature", verdict["identity"])

    def test_the_bundle_binds_the_bytes_it_reviewed(self):
        self.write()
        bundle = self.bundle()
        reviewed = bundle["reviewed_bundle"]
        self.assertEqual(reviewed["manifest_sha256"], sha256_file(GENUINE / "manifest.json"))
        self.assertEqual(reviewed["ledger_sha256"], sha256_file(GENUINE / "ledger.jsonl"))
        self.assertEqual(reviewed["anchor"]["anchor_id"], "anchor-20261027-0002")
        self.assertTrue(reviewed["anchor"]["verified"])

    def test_the_bundle_records_every_oracle_identity(self):
        self.write()
        bundle = self.bundle()
        identities = bundle["oracle_identities"]
        self.assertEqual(sorted(identities), ["adversarial", "authenticity",
                                              "containment", "correctness"])
        for name, identity in identities.items():
            self.assertIn(identity["mode"], {"chain-signed", "digest-only", "unanchored"})
            self.assertIn(identity["oracle_class"], {"model", "deterministic"})
            self.assertTrue(identity["mandate_version"])

    def test_the_anchor_signs_the_bundle_digest(self):
        self.write()
        bundle_doc = json.loads((self.out / cli.BUNDLE_NAME).read_text(encoding="utf-8"))
        anchor_doc = json.loads((self.out / cli.ANCHOR_NAME).read_text(encoding="utf-8"))
        self.assertEqual(anchor_doc["subject"]["bundle_sha256"],
                         sha256_file(self.out / cli.BUNDLE_NAME))
        self.assertEqual(anchor_doc["subject"]["run_id"], GENUINE_RUN_ID)
        ok, reason = anchor.verify_receipt(anchor_doc, support.AUTHORITY)
        self.assertTrue(ok, reason)
        self.assertEqual(
            bundle_doc["bundle_digest"],
            "sha256:" + anchor.canonical_digest(
                {k: v for k, v in bundle_doc.items() if k != "identity"}
            ),
        )

    def test_a_blocked_run_exits_non_zero_and_still_writes_the_record(self):
        code = self.write(FORGED)
        self.assertEqual(code, cli.EXIT_BLOCKED)
        bundle = self.bundle()
        self.assertEqual(bundle["decision"], "block")
        self.assertFalse(bundle["admitted"])


class BundleIsTamperEvident(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / "bundle"
        cli.main([str(support.evidence_copy(GENUINE)), "--out", str(self.out)] + JUDGE_ARGS)
        self.bundle_path = self.out / cli.BUNDLE_NAME
        self.anchor_path = self.out / cli.ANCHOR_NAME

    def tearDown(self):
        self._tmp.cleanup()

    def test_a_pristine_bundle_verifies(self):
        self.assertEqual(cli.verify_bundle(self.out), [])

    def test_an_edited_verdict_fails_verification(self):
        bundle = json.loads(self.bundle_path.read_text(encoding="utf-8"))
        bundle["verdicts"][0]["verdict"] = "pass"
        bundle["verdicts"][0]["claims"] = []
        self.bundle_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
        violations = cli.verify_bundle(self.out)
        self.assertTrue(violations, "an edited verdict verified clean")
        self.assertTrue(any("signature" in v or "digest" in v for v in violations), violations)

    def test_an_edited_decision_fails_verification(self):
        bundle = json.loads(self.bundle_path.read_text(encoding="utf-8"))
        blocked = Path(self._tmp.name) / "bundle2"
        cli.main([str(support.evidence_copy(FORGED)), "--out", str(blocked)] + JUDGE_ARGS)
        doc = json.loads((blocked / cli.BUNDLE_NAME).read_text(encoding="utf-8"))
        self.assertEqual(doc["decision"], "block")
        doc["decision"] = "pass"
        doc["admitted"] = True
        (blocked / cli.BUNDLE_NAME).write_text(json.dumps(doc, indent=2), encoding="utf-8")
        violations = cli.verify_bundle(blocked)
        self.assertTrue(violations)
        self.assertTrue(any("digest" in v or "signature" in v or "anchor" in v for v in violations), violations)

    def test_editing_the_anchor_subject_fails_verification(self):
        doc = json.loads(self.anchor_path.read_text(encoding="utf-8"))
        doc["subject"]["ledger_sha256"] = "0" * 64
        self.anchor_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        violations = cli.verify_bundle(self.out)
        self.assertTrue(violations)
        self.assertTrue(any("anchor" in v.lower() for v in violations), violations)

    def test_a_bundle_whose_reviewed_bytes_changed_fails_verification(self):
        """Tamper-evident at rest means the run's own bytes are re-hashed."""
        copy = support.evidence_copy(GENUINE)
        out = Path(self._tmp.name) / "bundle3"
        cli.main([str(copy), "--out", str(out)] + JUDGE_ARGS)
        self.assertEqual(cli.verify_bundle(out), [])
        manifest = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
        manifest["units"][0]["work_unit"] = "WU-SOMETHING-ELSE"
        (copy / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        violations = cli.verify_bundle(out)
        self.assertTrue(violations)
        self.assertTrue(any("manifest" in v.lower() for v in violations), violations)


if __name__ == "__main__":
    unittest.main()
