"""Tests for cli.py — exit codes and output shape."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cli  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

CONTROL_TAGS = "gaot1, rollback, durability"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def base(self, *rest):
        return ["check", str(self.repo), "--exclusions", str(self.repo / "none.json")]

    def test_error_exit_code_is_1(self):
        write(self.repo / "tool.py", "# RULING: ghost\n")
        code, out, _ = run_cli(self.base())
        self.assertEqual(code, 1)
        self.assertIn("ghost", out)

    def test_warnings_only_exit_code_is_0(self):
        add_node(self.repo, "rollback-node", strength=9, tags=CONTROL_TAGS)
        code, out, _ = run_cli(self.base())
        self.assertEqual(code, 0)
        self.assertIn("binding_undeclared", out)

    def test_clean_run_exits_0_with_no_findings(self):
        add_node(self.repo, "node-a")
        code, out, _ = run_cli(self.base())
        self.assertEqual(code, 0)

    def test_json_flag_emits_parseable_json(self):
        write(self.repo / "tool.py", "# RULING: ghost\n")
        code, out, _ = run_cli(self.base() + ["--json"])
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["errors"], 1)
        self.assertIn("marker_without_node", payload["outcomes"])

    def test_json_flag_output_is_only_json(self):
        add_node(self.repo, "node-a")
        code, out, _ = run_cli(self.base() + ["--json"])
        self.assertEqual(code, 0)
        json.loads(out)

    def test_missing_repo_path_is_a_usage_error(self):
        code, _, err = run_cli(["check"])
        self.assertEqual(code, 2)
        self.assertTrue(err)

    def test_nonexistent_repo_path_exits_2(self):
        code, _, err = run_cli(["check", str(self.repo / "nope")])
        self.assertEqual(code, 2)
        self.assertTrue(err)

    def test_no_subcommand_is_a_usage_error(self):
        code, _, err = run_cli([])
        self.assertEqual(code, 2)
        self.assertTrue(err)

    def test_ignore_flag_is_accepted_and_applied(self):
        add_node(self.repo, "node-a")
        write(self.repo / "tool.py", "# RULING: node-a\n")
        write(self.repo / "fixtures" / "f.py", "# RULING: ghost\n")
        code, out, _ = run_cli(self.base() + ["--ignore", "fixtures/*"])
        self.assertEqual(code, 0)

    def test_ignore_flag_can_repeat(self):
        add_node(self.repo, "node-a")
        write(self.repo / "x" / "a.py", "# RULING: ghost\n")
        write(self.repo / "y" / "b.py", "# RULING: ghost\n")
        code, _, _ = run_cli(self.base() + ["--ignore", "x/*", "--ignore", "y/*"])
        self.assertEqual(code, 0)

    def test_controls_flag_is_accepted(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        controls = self.repo / "controls.json"
        controls.write_text(json.dumps([{"path": "tool.py", "symbol": "capture"}]))
        code, out, _ = run_cli(self.base() + ["--controls", str(controls)])
        self.assertEqual(code, 0)
        self.assertIn("control_without_ruling", out)


if __name__ == "__main__":
    unittest.main()
