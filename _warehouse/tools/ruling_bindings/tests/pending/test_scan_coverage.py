"""Item 3 — the scanner must not be blind where controls actually live.

Every case here was a silent miss: no marker, no note, no count. A report that
says a 4.9 MB file was "scanned" when it was never read is worse than no report,
because it converts an unknown into a false clean.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
import markers  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

NODE = "a-live-control-2026-10-27"


class ScanCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def scan(self, **kwargs):
        return markers.scan_tree(self.repo, **kwargs)

    def nodes_named(self):
        return [m.node for m in self.scan().markers]

    def report(self):
        return check.check(self.repo, exclusions_path=None, controls_path=None)


class ControlsLiveInMoreThanCodeFiles(ScanCase):
    def test_a_marker_in_a_json_file_is_found(self):
        # .claude/settings.json is a live control site.
        write(
            self.repo / ".claude" / "settings.json",
            '{\n  "deny": ["Bash(rm -rf)"],\n  "note": "RULING: %s"\n}\n' % NODE,
        )
        self.assertEqual(self.nodes_named(), [NODE])

    def test_a_marker_in_an_extensionless_makefile_is_found(self):
        write(self.repo / "Makefile", f"# RULING: {NODE}\ndeploy:\n\techo hi\n")
        self.assertEqual(self.nodes_named(), [NODE])

    def test_a_marker_in_a_dockerfile_is_found(self):
        write(self.repo / "Dockerfile", f"# RULING: {NODE}\nFROM python:3.13\n")
        self.assertEqual(self.nodes_named(), [NODE])

    def test_a_marker_in_markdown_frontmatter_is_found(self):
        write(
            self.repo / ".claude" / "agents" / "board-cto.md",
            f"---\nname: board-cto\ntools: Read, Grep, Glob, Write\nruling: RULING: {NODE}\n---\n\nProse.\n",
        )
        self.assertEqual(self.nodes_named(), [NODE])

    def test_markdown_prose_is_still_not_scanned(self):
        write(self.repo / "NOTES.md", f"RULING: {NODE}\n")
        write(self.repo / "notes.txt", f"RULING: {NODE}\n")
        self.assertEqual(self.nodes_named(), [])

    def test_a_marker_in_terraform_is_found(self):
        write(self.repo / "infra.tf", f'# RULING: {NODE}\nresource "x" "y" {{}}\n')
        self.assertEqual(self.nodes_named(), [NODE])


class SplitMarkersAreJoined(ScanCase):
    def test_marker_split_across_two_comment_lines_is_found(self):
        write(
            self.repo / "tool.py",
            f"# RULING:\n#   {NODE}\nMAX_FILES = 2000\n",
        )
        found = self.scan().markers
        self.assertEqual([m.node for m in found], [NODE], [str(m) for m in found])
        self.assertEqual(found[0].line, 1)

    def test_a_hyphenated_name_broken_across_lines_is_found(self):
        write(
            self.repo / "tool.py",
            "# RULING: a-live-control-\n#   2026-10-27\nMAX_FILES = 2000\n",
        )
        self.assertEqual(self.nodes_named(), [NODE])

    def test_a_name_broken_across_lines_inside_a_docstring_is_found(self):
        write(
            self.repo / "tool.py",
            'def capture():\n    """Capture.\n\n    RULING: a-live-control-\n    2026-10-27\n    """\n',
        )
        self.assertEqual(self.nodes_named(), [NODE])

    def test_a_bare_prefix_does_not_swallow_the_next_prose_line(self):
        write(
            self.repo / "tool.py",
            "# RULING:\nThe control must fail closed.\n",
        )
        self.assertEqual(self.nodes_named(), [])

    def test_two_markers_on_consecutive_lines_are_not_merged(self):
        write(self.repo / "tool.py", "# RULING: node-one\n# RULING: node-two\n")
        self.assertEqual(self.nodes_named(), ["node-one", "node-two"])


class NothingIsSkippedSilently(ScanCase):
    def test_an_oversize_file_is_not_counted_as_scanned(self):
        big = self.repo / "blob.json"
        big.write_text("x" * (markers.MAX_SCAN_BYTES + 10), encoding="utf-8")
        write(self.repo / "tool.py", "x = 1\n")
        scan = self.scan()
        self.assertEqual(scan.files_scanned, 1)
        self.assertEqual(len(scan.skipped_files), 1)
        self.assertEqual(scan.skipped_files[0][0], "blob.json")
        self.assertIn("MAX_SCAN_BYTES", scan.skipped_files[0][1])

    def test_an_oversize_file_is_named_in_the_report_notes(self):
        big = self.repo / "blob.json"
        big.write_text("x" * (markers.MAX_SCAN_BYTES + 10), encoding="utf-8")
        add_node(self.repo, "node-a")
        notes = "\n".join(self.report().notes)
        self.assertIn("blob.json", notes)

    def test_skipped_extensions_are_named(self):
        write(self.repo / "notes.txt", "prose\n")
        write(self.repo / "page.html", "<p>hi</p>\n")
        add_node(self.repo, "node-a")
        notes = "\n".join(self.report().notes)
        self.assertIn(".txt", notes)

    def test_a_marker_in_an_html_file_is_found_not_skipped(self):
        write(self.repo / "page.html", f"<!-- RULING: {NODE} -->\n<p>hi</p>\n")
        self.assertEqual(self.nodes_named(), [NODE])

    def test_excluded_directories_are_named(self):
        write(self.repo / "_archive" / "old.py", f"# RULING: {NODE}\n")
        add_node(self.repo, "node-a")
        notes = "\n".join(self.report().notes)
        self.assertIn("_archive", notes)

    def test_no_note_is_emitted_for_a_clean_tree(self):
        write(self.repo / "tool.py", "x = 1\n")
        self.assertEqual(self.scan().skipped_files, ())

    def test_files_scanned_matches_files_actually_read(self):
        write(self.repo / "a.py", "x = 1\n")
        write(self.repo / "b.json", "{}")
        write(self.repo / "Makefile", "all:\n\ttrue\n")
        self.assertEqual(self.scan().files_scanned, 3)


if __name__ == "__main__":
    unittest.main()
