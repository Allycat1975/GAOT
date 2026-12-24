"""Item 7 — the checker has to be invoked, and its default has to be green.

Nothing in the repo ran this tool, and the documented bare command failed on the
tool's own fixtures, so a reader's first run was red. Both are fixed here: the
fixture ignore is baked into the default, and a PostToolUse hook in
``.claude/settings.json`` runs the check on every Write|Edit, focused on the file
that was just written.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
import cli  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

TOOL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOL_DIR.parents[2]
HOOK = TOOL_DIR / "hook_post_binding_check.ps1"
SETTINGS = REPO_ROOT / ".claude" / "settings.json"

POWERSHELL = None
for candidate in ("powershell", "pwsh"):
    try:
        subprocess.run(
            [candidate, "-NoProfile", "-Command", "exit 0"],
            capture_output=True,
            timeout=60,
        )
        POWERSHELL = candidate
        break
    except (OSError, subprocess.SubprocessError):
        continue


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class DefaultIsGreenTests(unittest.TestCase):
    """The bare, documented command must not fail on the tool's own fixtures."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_bare_check_ignores_the_tools_own_fixtures(self):
        add_node(self.repo, "node-a")
        write(self.repo / "tool.py", "# RULING: node-a\n")
        write(
            self.repo / "_warehouse" / "tools" / "ruling_bindings" / "tests" / "fixture.py",
            "# RULING: ghost-from-a-fixture\n",
        )
        code, out, _ = run_cli(["check", str(self.repo)])
        self.assertEqual(code, 0, out)
        self.assertNotIn("ghost-from-a-fixture", out)

    def test_the_default_ignore_does_not_hide_a_real_finding(self):
        write(self.repo / "tool.py", "# RULING: ghost\n")
        code, out, _ = run_cli(["check", str(self.repo)])
        self.assertEqual(code, 1, out)
        self.assertIn("ghost", out)

    def test_an_explicit_ignore_is_additive_to_the_default(self):
        add_node(self.repo, "node-a")
        write(self.repo / "fixtures" / "f.py", "# RULING: ghost\n")
        write(
            self.repo / "_warehouse" / "tools" / "ruling_bindings" / "tests" / "f.py",
            "# RULING: fixture-ghost\n",
        )
        code, out, _ = run_cli(["check", str(self.repo), "--ignore", "fixtures/*"])
        self.assertEqual(code, 0, out)

    def test_the_default_ignore_is_declared_in_one_place(self):
        self.assertIn("_warehouse/tools/ruling_bindings/tests/*", check.DEFAULT_IGNORE)


class FocusTests(unittest.TestCase):
    """The hook runs the same check, restricted to the file that changed."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_focus_restricts_findings_to_the_named_path(self):
        write(self.repo / "a.py", "# RULING: ghost-a\n")
        write(self.repo / "b.py", "# RULING: ghost-b\n")
        report = check.check(
            self.repo, exclusions_path=None, controls_path=None, focus=["a.py"]
        )
        findings = report.by_outcome(check.MARKER_WITHOUT_NODE)
        self.assertEqual([f.path for f in findings], ["a.py"], report.render())

    def test_focus_accepts_an_absolute_path(self):
        write(self.repo / "a.py", "# RULING: ghost-a\n")
        report = check.check(
            self.repo,
            exclusions_path=None,
            controls_path=None,
            focus=[str(self.repo / "a.py")],
        )
        self.assertEqual(len(report.by_outcome(check.MARKER_WITHOUT_NODE)), 1)

    def test_focus_on_a_path_outside_the_repo_checks_nothing(self):
        write(self.repo / "a.py", "# RULING: ghost-a\n")
        report = check.check(
            self.repo,
            exclusions_path=None,
            controls_path=None,
            focus=["/definitely/not/here.py"],
        )
        self.assertEqual(report.by_outcome(check.MARKER_WITHOUT_NODE), ())

    def test_focus_keeps_the_bind_direction_for_the_focused_file(self):
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        add_node(
            self.repo,
            "bind-node",
            strength=9,
            tags="rollback",
            binds=["tool.py::MAX_FILES"],
        )
        report = check.check(
            self.repo, exclusions_path=None, controls_path=None, focus=["tool.py"]
        )
        self.assertEqual(len(report.by_outcome("binding_without_marker")), 1)


class HookWiringTests(unittest.TestCase):
    def test_the_hook_script_exists(self):
        self.assertTrue(HOOK.is_file(), HOOK)

    def test_post_tool_use_invokes_the_binding_check_hook(self):
        payload = json.loads(SETTINGS.read_text(encoding="utf-8"))
        commands = [
            hook["command"]
            for entry in payload["hooks"]["PostToolUse"]
            for hook in entry["hooks"]
        ]
        matching = [c for c in commands if "hook_post_binding_check.ps1" in c]
        self.assertEqual(len(matching), 1, commands)
        self.assertIn("ruling_bindings", matching[0])

    def run_hook(self, payload):
        proc = subprocess.run(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HOOK)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=180,
            cwd=str(REPO_ROOT),
            env={**os.environ, "PYTHONPATH": str(TOOL_DIR)},
        )
        return proc.returncode, proc.stdout, proc.stderr

    @unittest.skipUnless(POWERSHELL, "powershell not available")
    def test_the_hook_fires_on_a_write_that_leaves_a_bind_unmarked(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp))
            write(repo / "tool.py", "MAX_FILES = 2000\n")
            add_node(
                repo,
                "bind-node",
                strength=9,
                tags="rollback",
                binds=["tool.py::MAX_FILES"],
            )
            code, out, err = self.run_hook(
                {"tool_input": {"file_path": str(repo / "tool.py")}, "cwd": str(repo)}
            )
        self.assertEqual(code, 0, f"a hook must never fail the turn: {err}")
        self.assertIn("binding_without_marker", out, f"{out}\n{err}")

    @unittest.skipUnless(POWERSHELL, "powershell not available")
    def test_the_hook_is_silent_when_the_write_is_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp))
            write(repo / "tool.py", "# RULING: bind-node\nMAX_FILES = 2000\n")
            add_node(
                repo,
                "bind-node",
                strength=9,
                tags="rollback",
                binds=["tool.py::MAX_FILES"],
            )
            code, out, err = self.run_hook(
                {"tool_input": {"file_path": str(repo / "tool.py")}, "cwd": str(repo)}
            )
        self.assertEqual(code, 0, err)
        self.assertNotIn("binding_without_marker", out)

    @unittest.skipUnless(POWERSHELL, "powershell not available")
    def test_the_hook_is_silent_for_a_binary_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp))
            (repo / "logo.png").write_bytes(b"\x89PNG\r\n")
            code, out, err = self.run_hook(
                {"tool_input": {"file_path": str(repo / "logo.png")}, "cwd": str(repo)}
            )
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "")

    @unittest.skipUnless(POWERSHELL, "powershell not available")
    def test_the_hook_survives_a_malformed_payload(self):
        proc = subprocess.run(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HOOK)],
            input="not json",
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
