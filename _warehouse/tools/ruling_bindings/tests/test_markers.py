"""Tests for markers.py — finding RULING: markers in a source tree."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import markers  # noqa: E402
from support import make_repo, write  # noqa: E402


class ParseMarkerTests(unittest.TestCase):
    def test_plain_marker(self):
        self.assertEqual(
            markers.parse_marker("RULING: rollback-capture-always-restore-manually-2026-08-18"),
            "rollback-capture-always-restore-manually-2026-08-18",
        )

    def test_marker_in_hash_comment(self):
        self.assertEqual(
            markers.parse_marker("# RULING: my-node-2026-01-01 capture always"),
            "my-node-2026-01-01",
        )

    def test_no_space_after_colon(self):
        self.assertEqual(markers.parse_marker("# RULING:my-node"), "my-node")

    def test_extra_spaces_after_colon(self):
        self.assertEqual(markers.parse_marker("RULING:   my-node"), "my-node")

    def test_trailing_prose_is_not_part_of_the_name(self):
        self.assertEqual(
            markers.parse_marker('RULING: my-node-2026-01-01 — "capture always, restore by hand"'),
            "my-node-2026-01-01",
        )

    def test_trailing_punctuation_stripped(self):
        self.assertEqual(markers.parse_marker("RULING: my-node."), "my-node")
        self.assertEqual(markers.parse_marker("RULING: my-node_"), "my-node")

    def test_placeholder_form_is_not_a_marker(self):
        # The ruling node itself writes the form as `RULING: <node-name>`.
        self.assertIsNone(markers.parse_marker("Every ruling carries a `RULING: <node-name>` marker."))

    def test_bare_prefix_without_name_is_not_a_marker(self):
        self.assertIsNone(markers.parse_marker("RULING:"))
        self.assertIsNone(markers.parse_marker("RULING:   "))

    def test_lowercase_prefix_is_not_a_marker(self):
        self.assertIsNone(markers.parse_marker("ruling: my-node"))

    def test_unrelated_text_is_not_a_marker(self):
        self.assertIsNone(markers.parse_marker("this line has no marker at all"))

    def test_prefix_embedded_in_an_identifier_is_not_a_marker(self):
        # `CONTROL_WITHOUT_RULING: WARNING` is a dict entry, not a marker.
        self.assertIsNone(markers.parse_marker("    CONTROL_WITHOUT_RULING: WARNING,"))
        self.assertIsNone(markers.parse_marker("_RULING: node-a"))
        self.assertIsNone(markers.parse_marker("xRULING: node-a"))

    def test_marker_inside_brackets_or_quotes_is_a_marker(self):
        self.assertEqual(markers.parse_marker('("RULING: node-a")'), "node-a")
        self.assertEqual(markers.parse_marker("[RULING: node-a]"), "node-a")


class ScanTreeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def scan(self):
        return markers.scan_tree(self.repo)

    def test_marker_in_comment(self):
        write(
            self.repo / "tool.py",
            """
            def restore():
                # RULING: capture-always-2026-01-01 restore is a human act
                return None
            """,
        )
        scan = self.scan()
        self.assertEqual(scan.by_node["capture-always-2026-01-01"][0].line, 3)
        self.assertEqual(scan.by_node["capture-always-2026-01-01"][0].path, "tool.py")

    def test_marker_in_docstring(self):
        write(
            self.repo / "tool.py",
            '''
            def capture():
                """
                Capture the boundary.

                RULING: capture-always-2026-01-01
                """
                return None
            ''',
        )
        scan = self.scan()
        nodes = [m.node for m in scan.markers]
        self.assertEqual(nodes, ["capture-always-2026-01-01"])

    def test_marker_in_module_constant(self):
        write(
            self.repo / "tool.py",
            """
            RULING_NODE = "RULING: capture-always-2026-01-01"
            """,
        )
        self.assertEqual(
            [m.node for m in self.scan().markers], ["capture-always-2026-01-01"]
        )

    def test_every_occurrence_is_reported(self):
        write(
            self.repo / "a.py",
            """
            # RULING: shared-node
            """,
        )
        write(
            self.repo / "pkg" / "b.py",
            "\n".join(
                [
                    "def f():",
                    '    """RULING: shared-node"""',
                    "",
                ]
            ),
        )
        scan = self.scan()
        self.assertEqual(len(scan.markers), 2)
        self.assertEqual(len(scan.by_node["shared-node"]), 2)
        self.assertEqual(
            sorted(m.path for m in scan.by_node["shared-node"]), ["a.py", "pkg/b.py"]
        )

    def test_markers_keep_file_order(self):
        write(
            self.repo / "a.py",
            """
            # RULING: first-node
            # RULING: second-node
            # RULING: first-node
            """,
        )
        self.assertEqual(
            [m.node for m in self.scan().markers],
            ["first-node", "second-node", "first-node"],
        )

    def test_lines_are_one_based(self):
        write(self.repo / "a.py", "\n\n# RULING: node-x\n")
        self.assertEqual(self.scan().markers[0].line, 3)

    def test_marker_text_is_the_source_line(self):
        write(self.repo / "a.py", "    # RULING: node-x\n")
        self.assertEqual(self.scan().markers[0].text, "# RULING: node-x")

    def test_skips_vendor_and_cache_directories(self):
        for skip in ("_vendor", "__pycache__", "node_modules", "_archive", ".git"):
            write(
                self.repo / skip / "x.py",
                """
                # RULING: ignored-node
                """,
            )
        self.assertEqual(self.scan().markers, ())

    def test_constant_names_ending_in_ruling_are_not_markers(self):
        write(
            self.repo / "check.py",
            """
            SEVERITY = {
                "control_without_ruling": WARNING,
                CONTROL_WITHOUT_RULING: WARNING,
            }
            """,
        )
        self.assertEqual(self.scan().markers, ())

    def test_skips_prose_files(self):
        write(
            self.repo / "NOTES.md",
            """
            Add a `RULING: some-node` marker here.
            RULING: prose-node
            """,
        )
        self.assertEqual(self.scan().markers, ())

    def test_scans_nested_packages(self):
        write(
            self.repo / "a" / "b" / "c" / "deep.py",
            """
            # RULING: deep-node
            """,
        )
        self.assertEqual([m.node for m in self.scan().markers], ["deep-node"])

    def test_binary_and_undecodable_files_do_not_crash(self):
        (self.repo / "blob.py").write_bytes(b"\xff\xfe\x00RULING: \xff")
        write(self.repo / "ok.py", "# RULING: good-node\n")
        self.assertEqual([m.node for m in self.scan().markers], ["good-node"])

    def test_files_scanned_counts_source_files(self):
        write(self.repo / "a.py", "x = 1\n")
        write(self.repo / "b.py", "y = 2\n")
        write(self.repo / "c.md", "prose\n")
        self.assertEqual(self.scan().files_scanned, 2)

    def test_empty_tree_is_not_an_error(self):
        scan = self.scan()
        self.assertEqual(scan.markers, ())
        self.assertEqual(dict(scan.by_node), {})

    def test_missing_root_raises(self):
        with self.assertRaises(FileNotFoundError):
            markers.scan_tree(self.repo / "does-not-exist")

    def test_multiple_markers_on_one_line(self):
        write(self.repo / "a.py", "# RULING: node-a RULING: node-b\n")
        self.assertEqual([m.node for m in self.scan().markers], ["node-a", "node-b"])

    def test_ignore_patterns_exclude_matching_files(self):
        write(self.repo / "tool.py", "# RULING: real-marker\n")
        write(self.repo / "tests" / "test_fixture.py", "# RULING: fixture-marker\n")
        scan = markers.scan_tree(self.repo, ignore=["tests/*"])
        self.assertEqual([m.node for m in scan.markers], ["real-marker"])
        self.assertEqual(scan.files_scanned, 1)

    def test_ignore_pattern_matching_nothing_is_harmless(self):
        write(self.repo / "tool.py", "# RULING: real-marker\n")
        scan = markers.scan_tree(self.repo, ignore=["nothing/*"])
        self.assertEqual([m.node for m in scan.markers], ["real-marker"])

    def test_ignore_accepts_multiple_patterns(self):
        write(self.repo / "a.py", "# RULING: from-a\n")
        write(self.repo / "b" / "b.py", "# RULING: from-b\n")
        write(self.repo / "c" / "c.py", "# RULING: from-c\n")
        scan = markers.scan_tree(self.repo, ignore=["b/*", "c/*"])
        self.assertEqual([m.node for m in scan.markers], ["from-a"])


if __name__ == "__main__":
    unittest.main()
