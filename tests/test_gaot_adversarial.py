import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from _warehouse.tools.gaot1 import runner
from _warehouse.tools.gaot1_durability.durability import ResumeIndex
from _warehouse.tools.system_health.routing_registry import dispatch_owner, route_path


class GaotAdversarialContractTests(unittest.TestCase):
    def test_default_route_cannot_become_an_active_owner_without_explicit_manifest_owner(self):
        route = route_path(Path.cwd(), "unclassified/artifact.md")
        with self.assertRaisesRegex(PermissionError, "explicit owner"):
            dispatch_owner(route)
        self.assertEqual(dispatch_owner(route, expected_owner="ceo_genesis_holdings"), "ceo_genesis_holdings")

    def test_role_and_avatar_must_both_be_full(self):
        licences = {
            "role-a": [("role", "FULL")],
            "avatar-a": [("avatar", "CONDITIONAL")],
        }
        allowed, reason = runner.licence_gate("role-a", licences, avatar="avatar-a")
        self.assertFalse(allowed)
        self.assertIn("avatar-a", reason)

    def test_escalation_classification_handles_markdown_duplicate_and_malformed_markers(self):
        self.assertEqual(runner.classify("**ESCALATE: need approval**")[0], "escalated")
        self.assertEqual(runner.classify("ESCALATE: one\nESCALATE: two")[0], "invalid_escalation")
        self.assertEqual(runner.classify("ESCALATE missing colon")[0], "invalid_escalation")
        self.assertEqual(runner.classify("ordinary bounded result")[0], "completed_unaided")

    def test_dry_run_and_incomplete_evidence_cannot_be_completed_unaided(self):
        self.assertNotEqual(runner.completion_gate({"dry_run": True}), "completed_unaided")
        self.assertNotEqual(runner.completion_gate({"dry_run": False, "worker": "hermes_rlm"}), "completed_unaided")

    def test_context_is_optional_and_not_added_implicitly_to_gaot_packet(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "CONTEXT.md").write_text("ambient context", encoding="utf-8")
            evidence = root / "evidence.json"
            evidence.write_text("{}", encoding="utf-8")
            unit = {
                "work_unit": "WU-1", "role": "security_auditor", "task": "inspect",
                "boundary": "output", "output_file": "output/result.md",
            }
            (root / "output").mkdir()
            with patch.object(runner, "GENESIS_ROOT", root):
                packet = runner._build_gaot_packet(unit, evidence, {"state": "NEUTRAL"})
            self.assertNotIn("CONTEXT", {item["name"] for item in packet["context_variables"]})

    def test_kernel_refuses_output_outside_boundary(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            boundary = root / "boundary"
            boundary.mkdir()
            unit = {"boundary": "boundary", "output_file": "outside.md"}
            with patch.object(runner, "GENESIS_ROOT", root):
                self.assertFalse(runner.write_worker_output(unit, "bounded", lambda *_: None))
            self.assertFalse((root / "outside.md").exists())

    def test_resume_only_skips_proven_completed_units(self):
        class Entry:
            def __init__(self, unit_id, outcome):
                self.kind = "unit/outcome"
                self.payload = {"unit_id": unit_id, "outcome": outcome}

        class Ledger:
            _entries = [Entry("done", "completed_unaided"), Entry("failed", "provider_failure")]

        self.assertEqual(ResumeIndex.completed_units(Ledger()), ["done"])

    def test_provider_failure_is_not_a_deterministic_success(self):
        self.assertEqual(runner.provider_failure_outcome({"is_error": True}), "provider_failure")
        self.assertEqual(runner.provider_failure_outcome({"is_error": False}), None)

    def test_unit_and_run_duration_breaches_are_retained(self):
        receipt = runner.runtime_budget_receipt(
            elapsed_s=11, unit_timeout=10, run_elapsed_s=20, run_timeout=15
        )
        self.assertEqual(receipt["status"], "breached")
        self.assertEqual(receipt["unit_status"], "breached")
        self.assertEqual(receipt["run_status"], "breached")

    def test_exact_output_contract_rejects_worker_added_sections(self):
        unit = {"exact_output": "# Receipt\n\n## Scope\nBounded."}
        ok, detail = runner.output_contract_check(
            unit, "# Receipt\n\n## Scope\nBounded.\n\n## Extra\nNot allowed."
        )
        self.assertFalse(ok)
        self.assertIn("exact output contract", detail)


class GaotEvidenceVerifierTests(unittest.TestCase):
    def test_independent_verifier_rejects_missing_required_evidence(self):
        from _warehouse.tools.gaot1.verify_run import verify_manifest

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            manifest = {
                "run_id": "run-1", "dry_run": False,
                "units": [{"outcome": "completed_unaided", "session": "sess-1"}],
            }
            result = verify_manifest(root, manifest)
            self.assertFalse(result["ok"])
            self.assertTrue(result["missing"])


if __name__ == "__main__":
    unittest.main()
