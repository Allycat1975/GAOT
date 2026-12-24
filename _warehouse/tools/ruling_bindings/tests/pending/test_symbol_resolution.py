"""Item 2 — the symbol test must resolve on definitions, not on mentions.

Eleven constructed cases, each of which the old word-boundary/indented-assignment
matcher either resolved when it should not have, or failed to report. Five of
them resolved before this file existed; the rest close the same hole in a
language the tool scans but never learned to read.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
import nodes  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402


class ResolveCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.repo = make_repo(self.base / "repo")

    def tearDown(self):
        self._tmp.cleanup()

    def resolve(self, path, symbol=None):
        binding = nodes.Binding(path=path, symbol=symbol)
        return nodes.resolve_binding(self.repo, binding)

    def assert_rejected(self, path, symbol=None, *, mentions=""):
        ok, detail = self.resolve(path, symbol)
        self.assertFalse(ok, f"{path}::{symbol} resolved but must not: {detail}")
        self.assertTrue(detail, "a rejection must say why")
        if mentions:
            self.assertIn(mentions, detail)
        return detail

    def assert_accepted(self, path, symbol=None):
        ok, detail = self.resolve(path, symbol)
        self.assertTrue(ok, f"{path}::{symbol} must resolve: {detail}")


class MentionIsNotADefinition(ResolveCase):
    def test_01_indented_local_inside_a_function_is_not_a_module_symbol(self):
        write(
            self.repo / "tool.py",
            "def outer():\n    MAX_FILES = 5\n    return MAX_FILES\n",
        )
        self.assert_rejected("tool.py", "MAX_FILES")

    def test_02_text_inside_a_docstring_does_not_resolve(self):
        write(
            self.repo / "tool.py",
            '"""\nMAX_FILES = 2000\n\nclass BoundaryCapture:\n    pass\n"""\n\nx = 1\n',
        )
        self.assert_rejected("tool.py", "MAX_FILES")
        self.assert_rejected("tool.py", "BoundaryCapture")

    def test_03_a_comment_in_a_non_python_language_does_not_resolve(self):
        write(self.repo / "tool.js", "// function capture() { ... }\nexport const x = 1;\n")
        self.assert_rejected("tool.js", "capture")

    def test_04_a_string_literal_does_not_resolve(self):
        write(self.repo / "tool.ts", 'const doc = "export function capture() {}";\n')
        self.assert_rejected("tool.ts", "capture")

    def test_05_path_only_bind_to_a_gutted_file_is_rejected(self):
        write(self.repo / "tool.py", "# nothing left here\n\n")
        detail = self.assert_rejected("tool.py", None)
        self.assertIn("no definition", detail.lower())

    def test_06_parent_directory_escape_is_rejected(self):
        write(self.base / "outside.py", "class Thing:\n    pass\n")
        detail = self.assert_rejected("../outside.py", "Thing")
        self.assertIn("..", detail)

    def test_07_nested_parent_escape_is_rejected(self):
        write(self.repo / "sub" / "keep.py", "x = 1\n")
        write(self.base / "outside.py", "class Thing:\n    pass\n")
        self.assert_rejected("sub/../../outside.py", "Thing")

    def test_08_absolute_path_is_rejected(self):
        outside = write(self.base / "outside.py", "class Thing:\n    pass\n")
        detail = self.assert_rejected(str(outside), "Thing")
        self.assertIn("absolute", detail.lower())

    def test_09_a_prose_mention_in_a_shell_script_does_not_resolve(self):
        write(
            self.repo / "deploy.sh",
            "#!/bin/sh\n# capture() is the control that refuses the dispatch\nset -e\n",
        )
        self.assert_rejected("deploy.sh", "capture")

    def test_10_an_unknown_extension_is_rejected_with_an_instruction(self):
        write(self.repo / "blob.weird", "thing is mentioned here\n")
        detail = self.assert_rejected("blob.weird", "thing")
        self.assertIn("whole file", detail.lower())

    def test_11_a_duplicate_module_definition_is_noted(self):
        write(self.repo / "tool.py", "MAX_FILES = 1\nMAX_FILES = 2\n")
        add_node(
            self.repo,
            "dup-node",
            strength=9,
            tags="rollback",
            binds=["tool.py::MAX_FILES"],
        )
        report = check.check(self.repo, exclusions_path=None, controls_path=None)
        self.assertEqual(report.by_outcome(check.NODE_WITHOUT_CODE), (), report.render())
        self.assertTrue(
            any("MAX_FILES" in note and "2" in note for note in report.notes),
            report.notes,
        )


class DeclaredSyntaxResolves(ResolveCase):
    def test_python_module_level_function_resolves(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        self.assert_accepted("tool.py", "capture")

    def test_python_module_level_class_resolves(self):
        write(self.repo / "tool.py", "class BoundaryCapture:\n    pass\n")
        self.assert_accepted("tool.py", "BoundaryCapture")

    def test_python_module_level_constant_resolves(self):
        write(self.repo / "tool.py", "MAX_FILES = 2000\n")
        self.assert_accepted("tool.py", "MAX_FILES")

    def test_python_annotated_module_level_assignment_resolves(self):
        write(self.repo / "tool.py", "MAX_FILES: int = 2000\n")
        self.assert_accepted("tool.py", "MAX_FILES")

    def test_python_async_def_resolves(self):
        write(self.repo / "tool.py", "async def capture():\n    return 1\n")
        self.assert_accepted("tool.py", "capture")

    def test_python_method_is_not_a_module_level_symbol(self):
        # Documented limit: a method is bound by its class or by the whole file.
        write(self.repo / "tool.py", "class Boundary:\n    def capture(self):\n        return 1\n")
        self.assert_rejected("tool.py", "capture")

    def test_typescript_exported_function_resolves(self):
        write(self.repo / "gate.ts", "export function refuseDispatch(): void {}\n")
        self.assert_accepted("gate.ts", "refuseDispatch")

    def test_typescript_exported_const_resolves(self):
        write(self.repo / "gate.ts", "export const MAX_LEVERAGE = 3;\n")
        self.assert_accepted("gate.ts", "MAX_LEVERAGE")

    def test_javascript_class_resolves(self):
        write(self.repo / "gate.js", "class SpendGate {\n  check() {}\n}\n")
        self.assert_accepted("gate.js", "SpendGate")

    def test_go_function_resolves(self):
        write(self.repo / "gate.go", 'func Refuse(w http.ResponseWriter) {}\n')
        self.assert_accepted("gate.go", "Refuse")

    def test_solidity_function_resolves(self):
        write(self.repo / "Gate.sol", "function halt() external {\n}\n")
        self.assert_accepted("Gate.sol", "halt")

    def test_shell_function_resolves(self):
        write(self.repo / "gate.sh", "refuse_dispatch() {\n  exit 1\n}\n")
        self.assert_accepted("gate.sh", "refuse_dispatch")

    def test_json_key_resolves(self):
        write(self.repo / "settings.json", '{\n  "deny": ["Bash(rm -rf)"]\n}\n')
        self.assert_accepted("settings.json", "deny")

    def test_yaml_key_resolves(self):
        write(self.repo / "gate.yaml", "enforcement:\n  mode: fail-closed\n")
        self.assert_accepted("gate.yaml", "enforcement")

    def test_whole_file_bind_to_real_code_is_accepted(self):
        write(self.repo / "tool.py", "def capture():\n    return 1\n")
        self.assert_accepted("tool.py", None)

    def test_whole_file_bind_to_an_empty_file_is_rejected(self):
        write(self.repo / "tool.py", "")
        self.assert_rejected("tool.py", None)

    def test_missing_path_is_still_rejected(self):
        detail = self.assert_rejected("nope.py", "Thing")
        self.assertIn("does not exist", detail)


if __name__ == "__main__":
    unittest.main()
