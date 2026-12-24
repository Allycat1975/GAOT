"""Ledger chain verification tests — the hashing must match the kernel exactly."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from service import ledger as ledger_mod
from service.config import DEFAULT_KERNEL_DIR

from .support import REAL_RUN_ID, copy_run

REAL_LEDGER = DEFAULT_KERNEL_DIR / "runs" / REAL_RUN_ID / "ledger.jsonl"


class LedgerShapeTests(unittest.TestCase):
    """The real run on disk must verify, and it must verify for the right reason."""

    @classmethod
    def setUpClass(cls):
        if not REAL_LEDGER.is_file():
            raise unittest.SkipTest(f"reference ledger not present: {REAL_LEDGER}")
        cls.report = ledger_mod.verify_ledger_file(REAL_LEDGER)

    def test_chain_is_valid(self):
        self.assertTrue(self.report["chainValid"], self.report["firstBreakReason"])
        self.assertIsNone(self.report["firstBreakSeq"])
        self.assertTrue(self.report["seqContiguous"])
        self.assertTrue(self.report["tornTail"] in (True, False))

    def test_kinds_are_the_declared_order(self):
        self.assertEqual(
            self.report["kinds"], ["run/start", "unit/start", "unit/outcome", "run/end"]
        )
        self.assertTrue(self.report["runStartPresent"])
        self.assertTrue(self.report["runEndPresent"])

    def test_hash_equals_the_kernel_formula(self):
        """Recompute with the literal kernel expression, independent of our helper."""
        entries = self.report["entries"]
        prev = "0" * 64
        for entry in entries:
            body = json.dumps(
                {"seq": entry["seq"], "ts_utc": entry["ts_utc"],
                 "kind": entry["kind"], "payload": entry["payload"]},
                sort_keys=True, separators=(",", ":"), ensure_ascii=True,
            )
            expected = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
            self.assertEqual(entry["entry_hash"], expected)
            self.assertEqual(entry["prev_hash"], prev)
            prev = entry["entry_hash"]

    def test_genesis_prev_hash(self):
        self.assertEqual(self.report["entries"][0]["prev_hash"], "0" * 64)


class TamperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not REAL_LEDGER.is_file():
            raise unittest.SkipTest(f"reference ledger not present: {REAL_LEDGER}")

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="w1-ledger-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _copy(self) -> Path:
        target = self.tmp / "ledger.jsonl"
        shutil.copy2(REAL_LEDGER, target)
        return target

    def test_tampered_payload_reports_first_break_seq(self):
        path = self._copy()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        target = lines[2]
        self.assertEqual(target["seq"], 3)
        target["payload"]["details"]["cost_usd"] = 123.45
        target["payload"]["details"]["boundary_violations"] = 7
        rewritten = [json.dumps(entry, sort_keys=True) for entry in lines]
        path.write_text("\n".join(rewritten) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertFalse(report["chainValid"])
        self.assertEqual(report["firstBreakSeq"], 3)
        self.assertIn("entry_hash", report["firstBreakReason"])

    def test_broken_link_reports_break_seq(self):
        path = self._copy()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        lines[1]["prev_hash"] = "f" * 64
        path.write_text("\n".join(json.dumps(e, sort_keys=True) for e in lines) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertFalse(report["chainValid"])
        self.assertEqual(report["firstBreakSeq"], 2)

    def test_first_entry_tamper_breaks_at_one(self):
        path = self._copy()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        lines[0]["payload"]["manifest_fingerprint"] = "0" * 64
        path.write_text("\n".join(json.dumps(e, sort_keys=True) for e in lines) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertFalse(report["chainValid"])
        self.assertEqual(report["firstBreakSeq"], 1)

    def test_deleted_entry_breaks_the_chain(self):
        path = self._copy()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        del lines[2]
        path.write_text("\n".join(json.dumps(e, sort_keys=True) for e in lines) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertFalse(report["chainValid"])
        self.assertEqual(report["firstBreakSeq"], 4)

    def test_rewritten_chain_is_caught_by_seq_contiguity(self):
        """A rewrite that fixes every hash still leaves a hole in seq."""
        path = self._copy()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        del lines[2]
        prev = "0" * 64
        for entry in lines:
            entry["prev_hash"] = prev
            entry["entry_hash"] = ledger_mod.compute_entry_hash(
                prev, entry["seq"], entry["ts_utc"], entry["kind"], entry["payload"]
            )
            prev = entry["entry_hash"]
        path.write_text("\n".join(json.dumps(e, sort_keys=True) for e in lines) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertTrue(report["chainValid"])
        self.assertFalse(report["seqContiguous"])
        self.assertEqual(report["seqBreakSeq"], 4)

    def test_torn_tail_is_reported_not_hidden(self):
        path = self._copy()
        text = path.read_text(encoding="utf-8")
        path.write_text(text + '{"seq": 5, "kind": "run/en', encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertTrue(report["tornTail"])
        self.assertTrue(report["chainValid"])
        self.assertEqual(report["entryCount"], 4)

    def test_garbage_in_the_middle_is_a_break(self):
        path = self._copy()
        lines = path.read_text(encoding="utf-8").splitlines()
        lines.insert(2, "not json at all")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        report = ledger_mod.verify_ledger_file(path)
        self.assertFalse(report["tornTail"])
        self.assertEqual(report["parseErrorIndex"], 3)
        self.assertEqual(report["entryCount"], 2)

    def test_copied_run_still_verifies(self):
        """The endpoint tests rely on copies; a copy must not change the answer."""
        run_dir = copy_run(self.tmp)
        report = ledger_mod.verify_ledger_file(run_dir / "ledger.jsonl")
        self.assertTrue(report["chainValid"])
        self.assertEqual(report["entryCount"], 4)


if __name__ == "__main__":
    unittest.main()
