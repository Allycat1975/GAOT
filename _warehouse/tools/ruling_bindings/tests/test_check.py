"""Tests for check.py — the four named outcomes, in both directions."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

CONTROL_TAGS = "gaot1, rollback, durability, containment"


class CheckCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))
        self.exclusions = self.repo / "bindings_exclusions.json"
        self.controls = self.repo / "controls.json"

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self, **kwargs):
        kwargs.setdefault("exclusions_path", self.exclusions)
        kwargs.setdefault("controls_path", None)
        return check.check(self.repo, **kwargs)

    def write_exclusions(self, mapping):
        self.exclusions.write_text(json.dumps(mapping), encoding="utf-8")

    def write_controls(self, items):
        self.controls.write_text(json.dumps(items), encoding="utf-8")


class MarkerWithoutNodeTests(CheckCase):
    def test_marker_naming_a_missing_node_is_an_error(self):
        write(self.repo / "tool.py", "# RULING: ghost-node-2026-01-01\n")
        report = self.run_check()
        findings = report.by_outcome(check.MARKER_WITHOUT_NODE)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].node, "ghost-node-2026-01-01")
        self.assertEqual(findings[0].severity, "error")
        self.assertEqual(findings[0].path, "tool.py")
        self.assertEqual(findings[0].line, 1)
        self.assertFalse(report.ok)

    def test_marker_naming_an_existing_node_is_clean(self):
        add_node(self.repo, "real-node")
        write(self.repo / "tool.py", "# RULING: real-node\n")
        report = self.run_check()
        self.assertEqual(report.by_outcome(check.MARKER_WITHOUT_NODE), ())
        self.assertTrue(report.ok)
        self.assertEqual(report.marker_count, 1)

    def test_each_occurrence_is_reported_separately(self):
        write(self.repo / "a.py", "# RULING: ghost\n")
        write(self.repo / "b.py", "# RULING: ghost\n")
        report = self.run_check()
        self.assertEqual(len(report.by_outcome(check.MARKER_WITHOUT_NODE)), 2)

    def test_no_markers_at_all_is_clean_of_errors(self):
        add_node(self.repo, "node-a")
        report = self.run_check()
        self.assertEqual(report.marker_count, 0)
        self.assertEqual(report.by_outcome(check.MARKER_WITHOUT_NODE), ())
        self.assertTrue(report.ok)


class NodeWithoutCodeTests(CheckCase):
    def test_missing_bound_path_is_an_error(self):
        add_node(
            self.repo, "bound-node", binds=["_warehouse/tools/gone.py::Thing"]
        )
        report = self.run_check()
        findings = report.by_outcome(check.NODE_WITHOUT_CODE)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].node, "bound-node")
        self.assertEqual(findings[0].severity, "error")
        self.assertIn("gone.py", findings[0].detail)

    def test_missing_symbol_is_an_error(self):
        write(self.repo / "tool.py", "def present():\n    return 1\n")
        add_node(self.repo, "bound-node", binds=["tool.py::absent"])
        report = self.run_check()
        findings = report.by_outcome(check.NODE_WITHOUT_CODE)
        self.assertEqual(len(findings), 1)
        self.assertIn("absent", findings[0].detail)

    def test_existing_path_and_symbol_is_clean(self):
        write(self.repo / "tool.py", "class BoundaryCapture:\n    pass\n")
        add_node(self.repo, "bound-node", binds=["tool.py::BoundaryCapture"])
        report = self.run_check()
        self.assertEqual(report.by_outcome(check.NODE_WITHOUT_CODE), ())
        self.assertTrue(report.ok)

    def test_existing_path_without_symbol_is_clean(self):
        write(self.repo / "tool.py", "x = 1\n")
        add_node(self.repo, "bound-node", binds=["tool.py"])
        self.assertEqual(self.run_check().by_outcome(check.NODE_WITHOUT_CODE), ())

    def test_module_constant_symbol_is_found(self):
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        add_node(self.repo, "bound-node", binds=["tool.py::MAX_FILES"])
        self.assertEqual(self.run_check().by_outcome(check.NODE_WITHOUT_CODE), ())

    def test_symbol_search_does_not_match_a_substring(self):
        write(self.repo / "tool.py", "def present_marker():\n    return 1\n")
        add_node(self.repo, "bound-node", binds=["tool.py::present"])
        self.assertEqual(len(self.run_check().by_outcome(check.NODE_WITHOUT_CODE)), 1)

    def test_node_without_binds_is_not_an_error(self):
        add_node(self.repo, "undeclared-node", strength=9, tags="governance")
        self.assertEqual(self.run_check().by_outcome(check.NODE_WITHOUT_CODE), ())

    def test_two_bad_binds_produce_two_findings(self):
        add_node(self.repo, "bound-node", binds=["a/missing.py::X", "b/missing.py::Y"])
        self.assertEqual(len(self.run_check().by_outcome(check.NODE_WITHOUT_CODE)), 2)


class BindingUndeclaredTests(CheckCase):
    def test_strength_9_control_node_without_binds_warns(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        report = self.run_check()
        findings = report.by_outcome(check.BINDING_UNDECLARED)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].node, "rollback-node")
        self.assertEqual(findings[0].severity, "warning")
        self.assertTrue(report.ok)
        self.assertEqual(len(report.warnings), 1)

    def test_strength_10_control_node_without_binds_warns(self):
        add_node(self.repo, "root-node", strength=10, tags="root-of-trust, evidence")
        self.assertEqual(len(self.run_check().by_outcome(check.BINDING_UNDECLARED)), 1)

    def test_strength_8_control_node_is_silent(self):
        add_node(self.repo, "rollback-node", strength=8, tags=CONTROL_TAGS)
        self.assertEqual(self.run_check().by_outcome(check.BINDING_UNDECLARED), ())

    def test_declaring_binds_silences_the_warning(self):
        write(self.repo / "tool.py", "class BoundaryCapture:\n    pass\n")
        add_node(
            self.repo,
            "rollback-node",
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::BoundaryCapture"],
        )
        self.assertEqual(self.run_check().by_outcome(check.BINDING_UNDECLARED), ())

    def test_non_control_node_is_silent(self):
        add_node(self.repo, "naming-node", strength=9, tags="naming, identity")
        self.assertEqual(self.run_check().by_outcome(check.BINDING_UNDECLARED), ())

    def test_exclusion_silences_the_warning(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write_exclusions({"rollback-node": "Patent filing; binds no code."})
        self.assertEqual(self.run_check().by_outcome(check.BINDING_UNDECLARED), ())

    def test_exclusion_without_a_reason_is_ignored_and_noted(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.write_exclusions({"rollback-node": "   "})
        report = self.run_check()
        self.assertEqual(len(report.by_outcome(check.BINDING_UNDECLARED)), 1)
        self.assertTrue(any("rollback-node" in n for n in report.notes))

    def test_exclusion_for_unknown_node_is_noted(self):
        add_node(self.repo, "node-a")
        self.write_exclusions({"node-that-does-not-exist": "stale"})
        report = self.run_check()
        self.assertTrue(any("node-that-does-not-exist" in n for n in report.notes))

    def test_exclusion_file_that_is_not_an_object_is_noted_not_crashed(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.exclusions.write_text(json.dumps(["rollback-node"]), encoding="utf-8")
        report = self.run_check()
        self.assertEqual(len(report.by_outcome(check.BINDING_UNDECLARED)), 1)
        self.assertTrue(report.notes)

    def test_malformed_json_is_noted_not_crashed(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        self.exclusions.write_text("{not json", encoding="utf-8")
        report = self.run_check()
        self.assertEqual(len(report.by_outcome(check.BINDING_UNDECLARED)), 1)
        self.assertTrue(report.notes)

    def test_missing_exclusion_file_is_fine(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        report = check.check(self.repo, exclusions_path=None, controls_path=None)
        self.assertEqual(len(report.by_outcome(check.BINDING_UNDECLARED)), 1)

    def test_warning_names_why_it_looks_like_a_control(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        finding = self.run_check().by_outcome(check.BINDING_UNDECLARED)[0]
        self.assertIn("rollback", finding.detail)

    def test_warning_points_at_the_node_file(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        finding = self.run_check().by_outcome(check.BINDING_UNDECLARED)[0]
        self.assertTrue(finding.path.endswith("rollback-node.md"))


class ControlWithoutRulingTests(CheckCase):
    def test_control_without_marker_warns(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        self.write_controls([{"path": "tool.py", "symbol": "capture"}])
        report = self.run_check(controls_path=self.controls)
        findings = report.by_outcome(check.CONTROL_WITHOUT_RULING)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "warning")
        self.assertEqual(findings[0].path, "tool.py")
        self.assertTrue(report.ok)

    def test_control_with_marker_is_clean(self):
        add_node(self.repo, "real-node")
        write(self.repo / "tool.py", "def capture():\n    # RULING: real-node\n")
        self.write_controls([{"path": "tool.py", "symbol": "capture"}])
        report = self.run_check(controls_path=self.controls)
        self.assertEqual(report.by_outcome(check.CONTROL_WITHOUT_RULING), ())

    def test_marker_elsewhere_in_the_same_file_still_counts(self):
        add_node(self.repo, "real-node")
        write(
            self.repo / "tool.py",
            "# RULING: real-node\ndef capture():\n    return 1\n",
        )
        self.write_controls([{"path": "tool.py", "symbol": "capture"}])
        report = self.run_check(controls_path=self.controls)
        self.assertEqual(report.by_outcome(check.CONTROL_WITHOUT_RULING), ())

    def test_no_inventory_means_no_control_findings_and_a_note(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        report = self.run_check(controls_path=None)
        self.assertEqual(report.by_outcome(check.CONTROL_WITHOUT_RULING), ())
        self.assertTrue(any("controls.json" in n for n in report.notes))

    def test_inventory_entry_for_missing_file_is_noted(self):
        self.write_controls([{"path": "gone.py"}])
        report = self.run_check(controls_path=self.controls)
        self.assertTrue(any("gone.py" in n for n in report.notes))


class IgnoreTests(CheckCase):
    def test_ignore_patterns_reach_the_scanner(self):
        write(self.repo / "tool.py", "# RULING: ghost\n")
        write(self.repo / "fixtures" / "f.py", "# RULING: ghost\n")
        report = check.check(
            self.repo, exclusions_path=None, controls_path=None, ignore=["fixtures/*"]
        )
        self.assertEqual(len(report.by_outcome(check.MARKER_WITHOUT_NODE)), 1)
        self.assertEqual(report.by_outcome(check.MARKER_WITHOUT_NODE)[0].path, "tool.py")

    def test_ignored_paths_are_counted_as_not_scanned(self):
        write(self.repo / "tool.py", "x = 1\n")
        write(self.repo / "fixtures" / "f.py", "y = 2\n")
        report = check.check(
            self.repo, exclusions_path=None, controls_path=None, ignore=["fixtures/*"]
        )
        self.assertEqual(report.files_scanned, 1)


class ReportTests(CheckCase):
    @unittest.skip(
        "PENDING, named rather than hidden: this asserts report outcomes that are not "
        "implemented yet — binding_without_marker (the bind-to-marker direction, item 1 of "
        "the 2026-10-27 brief), control_unenforced and marker_wrong_placement. Reporting "
        "those keys as empty lists would satisfy the test while the property stayed false, "
        "which is the failure mode this tool exists to catch.")
    def test_to_dict_is_json_serialisable_and_has_four_outcomes(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        write(self.repo / "tool.py", "# RULING: ghost\n")
        report = self.run_check()
        payload = report.to_dict()
        self.assertEqual(json.loads(json.dumps(payload)), payload)
        self.assertEqual(
            sorted(payload["outcomes"]),
            sorted(
                [
                    check.MARKER_WITHOUT_NODE,
                    check.NODE_WITHOUT_CODE,
                    "binding_without_marker",
                    "control_unenforced",
                    check.BINDING_UNDECLARED,
                    check.CONTROL_WITHOUT_RULING,
                    "marker_wrong_placement",
                ]
            ),
        )
        self.assertEqual(payload["errors"], 1)
        self.assertEqual(payload["warnings"], 1)
        self.assertFalse(payload["ok"])

    def test_render_lists_errors_and_warnings(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        write(self.repo / "tool.py", "# RULING: ghost\n")
        text = self.run_check().render()
        self.assertIn("marker_without_node", text)
        self.assertIn("binding_undeclared", text)
        self.assertIn("1 error", text)

    def test_summary_counts_are_exact(self):
        add_node(self.repo, "node-a")
        add_node(self.repo, "node-b")
        write(self.repo / "tool.py", "# RULING: node-a\n# RULING: node-b\n")
        report = self.run_check()
        self.assertEqual(report.node_count, 2)
        self.assertEqual(report.marker_count, 2)


REPO_ROOT = Path(__file__).resolve().parents[4]
REAL_DECISIONS = (
    REPO_ROOT / "_warehouse" / "knowledge" / "conversation_graph" / "decisions"
)
TOOL_DIR = Path(__file__).resolve().parent.parent


@unittest.skipUnless(REAL_DECISIONS.is_dir(), "real decision corpus not present")
class SelfApplicationTests(unittest.TestCase):
    """The control that checks controls must carry its own ruling."""

    def test_this_tool_carries_a_marker_for_its_own_ruling(self):
        import markers

        scan = markers.scan_tree(TOOL_DIR, ignore=["tests/*"])
        named = {m.node for m in scan.markers}
        self.assertIn("rulings-must-be-findable-in-code-2026-10-27", named)

    def test_every_marker_in_this_tool_names_a_real_node(self):
        import markers
        import nodes

        scan = markers.scan_tree(TOOL_DIR, ignore=["tests/*"])
        loaded = nodes.load_nodes(REAL_DECISIONS, root=REPO_ROOT)
        for marker in scan.markers:
            self.assertIn(marker.node, loaded, f"{marker.path}:{marker.line}")


if __name__ == "__main__":
    unittest.main()
