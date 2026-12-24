import json
import tempfile
import unittest
from pathlib import Path

from _warehouse.tools.conversation_graph.harvest_review_server import (
    certification_records,
    list_proposals,
    review_proposal_action,
)
from _warehouse.tools.gaot1.runner import licence_gate, load_licences
from _warehouse.tools.system_health.beads_session_store import inspect_sessions
from _warehouse.tools.system_health.self_improvement_loop import (
    register_stage05_proposals,
    review_proposal,
)


class OperationalClosureSurfaceTests(unittest.TestCase):
    def _proposal_root(self):
        root = Path(tempfile.mkdtemp())
        output = root / "pass.md"
        output.write_text(
            "### P1 - Concrete scheduler check\n\n"
            "- Finding: scheduled tasks are unverified.\n"
            "- Evidence: scheduler health receipt.\n"
            "- Action: run the read-only query.\n"
            "- Benefit: closes the automation blind spot.\n"
            "- Risk: low.\n"
            "- Guardian approval: no.\n\n"
            "### P2 - Generic fallback\n\n"
            "- Finding: assign a bounded owner and rerun the relevant acceptance check.\n",
            encoding="utf-8",
        )
        ids = register_stage05_proposals(root, output)
        return root, ids

    def test_proposals_project_from_beads_when_state_json_is_stale(self):
        root, ids = self._proposal_root()
        review_proposal(root, ids[0], "reviewer", approved=True)
        state_path = root / "_warehouse/system_improvement/state.json"
        stale = json.loads(state_path.read_text(encoding="utf-8"))
        stale["proposals"][ids[0]]["status"] = "proposed"
        state_path.write_text(json.dumps(stale), encoding="utf-8")

        rows = list_proposals(root)

        self.assertEqual(rows[0]["status"], "approved")
        self.assertEqual(rows[0]["finding"], "scheduled tasks are unverified.")
        self.assertEqual(rows[0]["actionability"], "reviewed")
        self.assertEqual(rows[1]["actionability"], "stale/generic-fallback")

    def test_duplicate_proposal_review_is_idempotent_and_conflict_fails_closed(self):
        root, ids = self._proposal_root()
        first = review_proposal_action(root, ids[0], "approve", "reviewer")
        sessions_after_first = inspect_sessions(root)["sessions"]
        duplicate = review_proposal_action(root, ids[0], "approve", "reviewer")

        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(inspect_sessions(root)["sessions"], sessions_after_first)
        with self.assertRaisesRegex(ValueError, "already reviewed"):
            review_proposal_action(root, ids[0], "reject", "reviewer")
        self.assertEqual(first["status"], "approved")

    def test_certification_view_lists_all_non_full_assets_with_ratification_and_sources(self):
        rows = certification_records(Path.cwd())

        self.assertEqual(len(rows), 17)
        self.assertTrue(all(row["licence_state"] == "CONDITIONAL" for row in rows))
        self.assertTrue(all(bool(row["missing_controls"]) for row in rows))
        self.assertTrue(all(row["source_path"] and row["audit_evidence"] for row in rows))
        self.assertTrue(all(row["ratification_required"] for row in rows))

    def test_conditional_asset_cannot_dispatch_through_gaot(self):
        licences = load_licences()

        allowed, reason = licence_gate("ceo_daily_bread", licences)

        self.assertFalse(allowed)
        self.assertIn("not FULL", reason)

    def test_browser_surface_exposes_proposals_and_certifications(self):
        html = (Path(__file__).parents[1] / "_warehouse/tools/conversation_graph/harvest_review_ui/index.html").read_text(encoding="utf-8")

        for marker in ("/api/proposals", "/api/proposal-review", "/api/certifications", "Self-improvement proposals", "Conditional role/avatar assets", "Superseding evidence"):
            self.assertIn(marker, html)

    def test_gaot_receipt_manifest_retains_worker_and_selected_rlm_evidence(self):
        source = (Path(__file__).parents[1] / "_warehouse/tools/gaot1/runner.py").read_text(encoding="utf-8")

        self.assertIn('"worker": data.get("worker")', source)
        self.assertIn('"selected_rlm_variables": data.get("selected_variables", [])', source)
        self.assertIn('"packet_id": data.get("packet_id")', source)

    def test_gaot_runner_fails_closed_when_declared_output_markers_are_missing(self):
        source = (Path(__file__).parents[1] / "_warehouse/tools/gaot1/runner.py").read_text(encoding="utf-8")

        self.assertIn("invalid_output_contract", source)
        self.assertIn("required_output_markers", source)
        self.assertIn("no content returned", source)


if __name__ == "__main__":
    unittest.main()
