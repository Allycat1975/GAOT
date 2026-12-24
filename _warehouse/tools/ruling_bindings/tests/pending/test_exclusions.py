"""Item 5 — "binds no code" and "binds a control nobody enforces" are different.

The shipped exclusions file used the second verdict as a reason for silence:
``dec-004-temenos-mainnet`` (strength 10, approved, real capital on mainnet under
a $3 smoke test) says "Trading decision; nothing in code enforces it." That
sentence is the failure the ruling exists to catch, used as the reason not to
report it. The schema has to distinguish the two, and the second must be loud.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
from support import add_node, make_repo  # noqa: E402

TOOL_DIR = Path(__file__).resolve().parent.parent
SHIPPED = TOOL_DIR / "bindings_exclusions.json"
CONTROL_TAGS = "gaot1, rollback, durability"
CONTROL_UNENFORCED = "control_unenforced"

MAINNET = "dec-004-temenos-mainnet"
LIVE = "temenos-live-trading-launched-hyperliquid"


class SplitSchemaTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))
        self.exclusions = self.repo / "bindings_exclusions.json"

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, payload):
        self.exclusions.write_text(json.dumps(payload), encoding="utf-8")
        return self.exclusions

    def run_check(self):
        return check.check(
            self.repo, exclusions_path=self.exclusions, controls_path=None
        )

    def test_binds_no_code_still_silences_the_undeclared_warning(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write({"binds_no_code": {"rollback-node": "Patent filing; binds no code."}})
        report = self.run_check()
        self.assertEqual(report.by_outcome(check.BINDING_UNDECLARED), ())
        self.assertEqual(report.by_outcome(CONTROL_UNENFORCED), ())

    def test_control_not_yet_enforced_is_reported_as_an_error(self):
        add_node(self.repo, "mainnet-node", strength=10, tags=CONTROL_TAGS)
        self.write(
            {
                "control_not_yet_enforced": {
                    "mainnet-node": "Real capital live; nothing in code enforces the cap."
                }
            }
        )
        report = self.run_check()
        findings = report.by_outcome(CONTROL_UNENFORCED)
        self.assertEqual(len(findings), 1, report.render())
        self.assertEqual(findings[0].severity, "error")
        self.assertEqual(findings[0].node, "mainnet-node")
        self.assertFalse(report.ok)
        # and it is not also reported as merely undeclared
        self.assertEqual(report.by_outcome(check.BINDING_UNDECLARED), ())

    def test_the_two_verdicts_are_not_interchangeable(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write(
            {"control_not_yet_enforced": {"rollback-node": "Not enforced anywhere."}}
        )
        report = self.run_check()
        self.assertEqual(report.by_outcome(check.BINDING_UNDECLARED), ())
        self.assertEqual(len(report.by_outcome(CONTROL_UNENFORCED)), 1)

    def test_the_legacy_flat_schema_is_read_as_binds_no_code_and_noted(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write({"rollback-node": "Patent filing; binds no code."})
        report = self.run_check()
        self.assertEqual(report.by_outcome(check.BINDING_UNDECLARED), ())
        self.assertTrue(any("binds_no_code" in note for note in report.notes), report.notes)

    def test_an_unknown_verdict_key_is_noted(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write({"some_other_verdict": {"rollback-node": "x"}})
        report = self.run_check()
        self.assertTrue(any("some_other_verdict" in note for note in report.notes), report.notes)

    def test_a_verdict_for_a_missing_node_is_noted(self):
        add_node(self.repo, "node-a")
        self.write({"control_not_yet_enforced": {"gone-node": "Was never enforced."}})
        report = self.run_check()
        self.assertTrue(any("gone-node" in note for note in report.notes), report.notes)

    def test_an_unenforced_verdict_on_a_node_that_now_binds_is_a_note(self):
        from support import write

        write(self.repo / "tool.py", "# RULING: rollback-node\nMAX_FILES = 2000\n")
        add_node(
            self.repo,
            "rollback-node",
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        self.write(
            {"control_not_yet_enforced": {"rollback-node": "Was not enforced."}}
        )
        report = self.run_check()
        self.assertEqual(report.by_outcome(CONTROL_UNENFORCED), (), report.render())
        self.assertTrue(any("rollback-node" in note for note in report.notes), report.notes)


class ShippedExclusionsTests(unittest.TestCase):
    def setUp(self):
        payload = json.loads(SHIPPED.read_text(encoding="utf-8"))
        self.payload = payload
        self.exclusions, self.notes = check._load_exclusions(SHIPPED)

    def test_the_file_uses_the_split_schema(self):
        self.assertIn("binds_no_code", self.payload)
        self.assertIn("control_not_yet_enforced", self.payload)

    def test_the_mainnet_node_is_no_longer_excluded_as_binds_no_code(self):
        self.assertNotIn(MAINNET, self.payload["binds_no_code"])
        self.assertNotIn(LIVE, self.payload["binds_no_code"])

    def test_the_mainnet_node_is_reopened_as_an_unenforced_control(self):
        self.assertIn(MAINNET, self.payload["control_not_yet_enforced"])
        self.assertIn(LIVE, self.payload["control_not_yet_enforced"])
        self.assertIn(MAINNET, self.exclusions.not_enforced)
        self.assertIn(LIVE, self.exclusions.not_enforced)

    def test_every_reason_states_what_is_missing(self):
        for name, reason in self.payload["control_not_yet_enforced"].items():
            with self.subTest(name):
                self.assertGreater(len(reason), 80, reason)

    def test_no_binds_no_code_reason_is_empty(self):
        for name, reason in self.payload["binds_no_code"].items():
            with self.subTest(name):
                self.assertTrue(reason.strip())


if __name__ == "__main__":
    unittest.main()
