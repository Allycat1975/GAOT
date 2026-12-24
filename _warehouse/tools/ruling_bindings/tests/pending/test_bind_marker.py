"""Item 1 — a declared bind must carry its marker *in the bound file*.

Item 6 — a marker must sit at the line or symbol it covers, not merely somewhere
in the same file.

The check reads markers only in the marker -> node direction, and reads a bind
only to ask whether the path and symbol still exist. A strength-9 node can
therefore bind ``tool.py::MAX_FILES`` while ``tool.py`` carries no marker at all
and the report stays green — the exact "ruling recorded only in prose" failure
the tool exists to prevent. These tests make that direction first-class.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

NODE = "rollback-capture-always-restore-manually-2026-08-18"
OTHER = "a-different-ruling-2026-01-01"
CONTROL_TAGS = "gaot1, rollback, durability, containment"

#: Outcome names under test. Written as strings on purpose: before the fix they
#: do not exist, and the failure has to be "the report said nothing" rather
#: than an ImportError.
BINDING_WITHOUT_MARKER = "binding_without_marker"
MARKER_WRONG_PLACEMENT = "marker_wrong_placement"


class BindMarkerCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self, **kwargs):
        kwargs.setdefault("exclusions_path", None)
        kwargs.setdefault("controls_path", None)
        return check.check(self.repo, **kwargs)

    def outcomes(self, name):
        return self.run_check().by_outcome(name)

    def write_controls(self, items):
        path = self.repo / "controls.json"
        path.write_text(json.dumps(items), encoding="utf-8")
        return path


class DeclaredBindNeedsItsMarker(BindMarkerCase):
    def test_a_bind_with_no_marker_in_its_file_is_an_error(self):
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        report = self.run_check()
        findings = report.by_outcome(BINDING_WITHOUT_MARKER)
        self.assertEqual(len(findings), 1, report.render())
        self.assertEqual(findings[0].severity, "error")
        self.assertEqual(findings[0].node, NODE)
        self.assertEqual(findings[0].path, "tool.py")
        self.assertIn(NODE, findings[0].detail)
        self.assertFalse(report.ok)

    def test_a_bind_with_its_marker_at_the_symbol_is_clean(self):
        write(self.repo / "tool.py", f"# RULING: {NODE}\nMAX_FILES = 2000\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        report = self.run_check()
        self.assertEqual(report.by_outcome(BINDING_WITHOUT_MARKER), (), report.render())
        self.assertEqual(report.by_outcome(MARKER_WRONG_PLACEMENT), (), report.render())
        self.assertTrue(report.ok, report.render())

    def test_a_marker_in_another_file_does_not_satisfy_the_bind(self):
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        write(self.repo / "elsewhere.py", f"# RULING: {NODE}\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        findings = self.run_check().by_outcome(BINDING_WITHOUT_MARKER)
        self.assertEqual(len(findings), 1, [str(f) for f in findings])
        self.assertEqual(findings[0].path, "tool.py")

    def test_a_marker_naming_another_node_does_not_satisfy_the_bind(self):
        write(self.repo / "tool.py", f"# RULING: {OTHER}\nMAX_FILES = 2000\n")
        add_node(self.repo, OTHER)
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        findings = self.run_check().by_outcome(BINDING_WITHOUT_MARKER)
        self.assertEqual(len(findings), 1, [str(f) for f in findings])

    def test_a_path_only_bind_also_needs_a_marker(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py"],
        )
        self.assertEqual(len(self.outcomes(BINDING_WITHOUT_MARKER)), 1)

    def test_two_unmarked_binds_produce_two_findings(self):
        write(self.repo / "tool.py", "MAX_FILES = 1\nMAX_TOTAL_BYTES = 2\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES", "tool.py::MAX_TOTAL_BYTES"],
        )
        self.assertEqual(len(self.outcomes(BINDING_WITHOUT_MARKER)), 2)

    def test_one_marker_covers_one_bind_not_the_whole_file(self):
        # One marker on MAX_FILES must not silently cover the second bind.
        write(
            self.repo / "tool.py",
            f"# RULING: {NODE}\nMAX_FILES = 1\nMAX_TOTAL_BYTES = 2\n",
        )
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES", "tool.py::MAX_TOTAL_BYTES"],
        )
        findings = self.outcomes(BINDING_WITHOUT_MARKER)
        self.assertEqual(len(findings), 1, [str(f) for f in findings])

    def test_the_bind_direction_does_not_need_controls_json(self):
        # controls.json is unshipped, so control_without_ruling is skipped
        # entirely; the bind direction has to stand on its own.
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        self.assertFalse((self.repo / "controls.json").exists())
        self.assertEqual(len(self.run_check().by_outcome(BINDING_WITHOUT_MARKER)), 1)

    def test_no_binds_means_no_binding_without_marker_finding(self):
        add_node(self.repo, NODE, strength=9, tags=CONTROL_TAGS)
        self.assertEqual(self.outcomes(BINDING_WITHOUT_MARKER), ())


class MarkerMustSitAtTheControl(BindMarkerCase):
    def test_a_marker_far_from_the_bound_symbol_is_reported_as_misplaced(self):
        lines = [f"# RULING: {NODE}"] + [f"PAD_{i} = {i}" for i in range(60)]
        lines.append("MAX_FILES = 2000")
        write(self.repo / "tool.py", "\n".join(lines) + "\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        report = self.run_check()
        # A marker exists in the file, so the bind is not "without a marker"…
        self.assertEqual(report.by_outcome(BINDING_WITHOUT_MARKER), ())
        # …but it does not sit at the symbol it claims to cover.
        misplaced = report.by_outcome(MARKER_WRONG_PLACEMENT)
        self.assertEqual(len(misplaced), 1, report.render())
        self.assertEqual(misplaced[0].severity, "warning")
        self.assertEqual(misplaced[0].path, "tool.py")
        self.assertIn("MAX_FILES", misplaced[0].detail)

    def test_a_marker_immediately_above_the_symbol_is_clean(self):
        lines = [f"PAD_{i} = {i}" for i in range(60)]
        lines.append(f"# RULING: {NODE}")
        lines.append("MAX_FILES = 2000")
        write(self.repo / "tool.py", "\n".join(lines) + "\n")
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::MAX_FILES"],
        )
        report = self.run_check()
        self.assertEqual(report.by_outcome(MARKER_WRONG_PLACEMENT), (), report.render())

    def test_a_marker_inside_the_bound_function_is_clean(self):
        write(
            self.repo / "tool.py",
            f"def capture():\n    # RULING: {NODE}\n    return 1\n",
        )
        add_node(
            self.repo,
            NODE,
            strength=9,
            tags=CONTROL_TAGS,
            binds=["tool.py::capture"],
        )
        report = self.run_check()
        self.assertEqual(report.by_outcome(MARKER_WRONG_PLACEMENT), (), report.render())
        self.assertEqual(report.by_outcome(BINDING_WITHOUT_MARKER), ())

    def test_controls_line_number_is_not_decorative(self):
        lines = [f"# RULING: {NODE}"] + [f"PAD_{i} = {i}" for i in range(80)]
        write(self.repo / "tool.py", "\n".join(lines) + "\n")
        controls = self.write_controls([{"path": "tool.py", "line": 70, "node": NODE}])
        report = self.run_check(controls_path=controls)
        self.assertEqual(report.by_outcome(check.CONTROL_WITHOUT_RULING), ())
        misplaced = report.by_outcome(MARKER_WRONG_PLACEMENT)
        self.assertEqual(len(misplaced), 1, report.render())
        self.assertIn("70", misplaced[0].detail)

    def test_controls_symbol_proximity_is_respected(self):
        lines = ["def unrelated():", "    return 0", "", ""]
        lines += [f"PAD_{i} = {i}" for i in range(40)]
        lines += ["def capture():", f"    # RULING: {NODE}", "    return 1"]
        write(self.repo / "tool.py", "\n".join(lines) + "\n")
        controls = self.write_controls(
            [{"path": "tool.py", "symbol": "capture", "node": NODE}]
        )
        report = self.run_check(controls_path=controls)
        self.assertEqual(report.by_outcome(check.CONTROL_WITHOUT_RULING), (), report.render())
        self.assertEqual(report.by_outcome(MARKER_WRONG_PLACEMENT), (), report.render())

    def test_a_marker_at_the_wrong_symbol_is_named(self):
        lines = [f"# RULING: {NODE}"] + [f"PAD_{i} = {i}" for i in range(40)]
        lines += ["def capture():", "    return 1"]
        write(self.repo / "tool.py", "\n".join(lines) + "\n")
        controls = self.write_controls(
            [{"path": "tool.py", "symbol": "capture", "node": NODE}]
        )
        report = self.run_check(controls_path=controls)
        misplaced = report.by_outcome(MARKER_WRONG_PLACEMENT)
        self.assertEqual(len(misplaced), 1, report.render())
        self.assertIn("capture", misplaced[0].detail)

    def test_no_marker_at_all_is_still_control_without_ruling(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        controls = self.write_controls([{"path": "tool.py", "symbol": "capture"}])
        report = self.run_check(controls_path=controls)
        self.assertEqual(len(report.by_outcome(check.CONTROL_WITHOUT_RULING)), 1)
        self.assertEqual(report.by_outcome(MARKER_WRONG_PLACEMENT), ())


if __name__ == "__main__":
    unittest.main()
