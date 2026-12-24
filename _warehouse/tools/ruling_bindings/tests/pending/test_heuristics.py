"""Item 4 — the undeclared heuristic has to read control language.

The detector fired on the word "enforced" and missed the verbs a control actually
uses. Seven constructed control nodes, five of which were silent before this
file existed.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
import nodes  # noqa: E402
from support import add_node, make_repo  # noqa: E402

#: Bodies written the way rulings are actually written: no tag says "control",
#: no word "enforced" appears.
CONTROL_BODIES = {
    "must-never": "The dispatcher must never spend without a recorded approval.\n",
    "blocked-unless": "Dispatch is blocked unless the licence gate has cleared.\n",
    "refused-at-the-gate": "An unsigned verdict is refused at the gate.\n",
    "forbids": "This ruling forbids a second capture of the same boundary.\n",
    "checked-before-spend": "The spend is checked before spend by the runner.\n",
    "caps": "The position caps at three dollars until the smoke test passes.\n",
    "halts": "Overwatch halts the run when the invariant breaks.\n",
}

#: A binds-less node that names a control site in its body.
BODY_WITH_PATH = (
    "The limit lives in `_warehouse/tools/gaot1_durability/durability.py` "
    "as MAX_FILES and must be read before capture.\n"
)


class BodyIndicatorTests(unittest.TestCase):
    def make(self, body, *, strength=9, tags="harness-design"):
        return nodes.parse_node_text(
            f"---\nname: n\ntags: [{tags}]\nstrength: {strength}\n---\n{body}"
        )

    def test_control_verbs_are_indicators(self):
        for name, body in CONTROL_BODIES.items():
            with self.subTest(name):
                node = self.make(body)
                self.assertTrue(
                    nodes.control_indicators(node),
                    f"{name} body was silent: {body!r}",
                )

    def test_a_bindless_node_that_names_a_path_is_a_control(self):
        node = self.make(BODY_WITH_PATH)
        reasons = nodes.control_indicators(node)
        self.assertTrue(any("names-code" in r for r in reasons), reasons)

    def test_a_pure_naming_node_is_still_silent(self):
        node = self.make(
            "The holding entity is called Genesis Holdings and its root folder "
            "carries the same name.\n",
            tags="naming, identity",
        )
        self.assertEqual(nodes.control_indicators(node), ())

    def test_a_gate_tag_strength_8_node_counts_as_a_control(self):
        node = self.make("A short body.\n", strength=8, tags="approval-gate")
        self.assertTrue(node.is_control_strength)

    def test_a_non_gate_tag_strength_8_node_does_not(self):
        node = self.make("A short body.\n", strength=8, tags="naming")
        self.assertFalse(node.is_control_strength)


class UndeclaredOutcomeTests(unittest.TestCase):
    """The heuristic has to reach the report, not just the helper."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self):
        return check.check(self.repo, exclusions_path=None, controls_path=None)

    def test_every_control_body_is_reported_as_undeclared(self):
        for name, body in CONTROL_BODIES.items():
            with self.subTest(name):
                for stale in (self.repo / "_warehouse" / "knowledge" / "conversation_graph" / "decisions").glob("*.md"):
                    stale.unlink()
                add_node(self.repo, name, strength=9, tags="harness-design", body=body)
                findings = self.run_check().by_outcome(check.BINDING_UNDECLARED)
                self.assertEqual(len(findings), 1, f"{name}: {self.run_check().render()}")

    def test_a_path_naming_node_is_reported_as_undeclared(self):
        add_node(
            self.repo,
            "path-node",
            strength=9,
            tags="harness-design",
            body=BODY_WITH_PATH,
        )
        findings = self.run_check().by_outcome(check.BINDING_UNDECLARED)
        self.assertEqual(len(findings), 1, self.run_check().render())
        self.assertIn("names-code", findings[0].detail)

    def test_strength_8_with_a_gate_tag_is_reported(self):
        add_node(self.repo, "gate-node", strength=8, tags="approval-gate", body="Short.\n")
        self.assertEqual(len(self.run_check().by_outcome(check.BINDING_UNDECLARED)), 1)

    def test_strength_8_without_a_gate_tag_is_silent(self):
        add_node(self.repo, "naming-node", strength=8, tags="naming", body="Short.\n")
        self.assertEqual(self.run_check().by_outcome(check.BINDING_UNDECLARED), ())

    def test_the_detail_does_not_grow_without_bound(self):
        body = "must never refuse reject block abort halt cap deny require check verify gate\n"
        add_node(self.repo, "noisy-node", strength=9, tags="harness", body=body)
        detail = self.run_check().by_outcome(check.BINDING_UNDECLARED)[0].detail
        self.assertLess(len(detail), 400)


if __name__ == "__main__":
    unittest.main()
