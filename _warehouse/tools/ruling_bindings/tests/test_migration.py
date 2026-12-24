"""Executable form of MIGRATION.md.

MIGRATION.md tells other agents to add specific markers and binds to files this tool does
not own. These tests check that the instructions are true: the marker text parses, the
proposed `path::symbol` entries resolve against the real repo, the cited line numbers are
the lines they claim to be, and a tree carrying exactly the proposed changes comes out
clean. If MIGRATION.md drifts from the code, this fails.
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402
import markers  # noqa: E402
import nodes  # noqa: E402
from support import add_node, make_repo, write  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]

#: (marker line as written in MIGRATION.md, node it must name)
PROPOSED_MARKERS = [
    ("# RULING: rollback-capture-always-restore-manually-2026-08-18",
     "rollback-capture-always-restore-manually-2026-08-18"),
    ('    """RULING: rollback-capture-always-restore-manually-2026-08-18 — capture always,',
     "rollback-capture-always-restore-manually-2026-08-18"),
    ("# RULING: root-of-trust-chain-plus-provider-2026-10-27",
     "root-of-trust-chain-plus-provider-2026-10-27"),
    ("    # RULING: root-of-trust-chain-plus-provider-2026-10-27 — anchored: true only",
     "root-of-trust-chain-plus-provider-2026-10-27"),
]

#: (node, path::symbol) pairs MIGRATION.md says the node owners should declare.
PROPOSED_BINDS = [
    ("rollback-capture-always-restore-manually-2026-08-18",
     "_warehouse/tools/gaot1_durability/durability.py::MAX_FILES"),
    ("rollback-capture-always-restore-manually-2026-08-18",
     "_warehouse/tools/gaot1_durability/durability.py::BoundaryCapture"),
    ("root-of-trust-chain-plus-provider-2026-10-27",
     "_warehouse/tools/gaot1_durability/anchor.py::CanisterAnchor"),
    ("root-of-trust-chain-plus-provider-2026-10-27",
     "factory/oracle/authenticity.py::_seal"),
]


class MarkerTextTests(unittest.TestCase):
    def test_every_proposed_marker_names_the_intended_node(self):
        for line, expected in PROPOSED_MARKERS:
            self.assertEqual(markers.parse_marker(line), expected, line)


@unittest.skipUnless(
    (REPO_ROOT / "_warehouse" / "tools" / "gaot1_durability" / "durability.py").is_file(),
    "real repo not present",
)
class RealRepoBindingTests(unittest.TestCase):
    def test_every_proposed_bind_resolves(self):
        for _node, raw in PROPOSED_BINDS:
            path, _, symbol = raw.partition("::")
            binding = nodes.Binding(path=path, symbol=symbol or None)
            resolved, detail = nodes.resolve_binding(REPO_ROOT, binding)
            self.assertTrue(resolved, f"{raw}: {detail}")

    def test_the_two_target_nodes_exist(self):
        loaded = nodes.load_nodes(
            REPO_ROOT / "_warehouse" / "knowledge" / "conversation_graph" / "decisions",
            root=REPO_ROOT,
        )
        for name, _ in PROPOSED_BINDS:
            self.assertIn(name, loaded)


class SimulatedMigrationTests(unittest.TestCase):
    """A tree carrying exactly MIGRATION.md's changes must come out clean."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_the_proposed_changes_clear_every_finding(self):
        rollback = "rollback-capture-always-restore-manually-2026-08-18"
        root = "root-of-trust-chain-plus-provider-2026-10-27"

        write(
            self.repo / "_warehouse" / "tools" / "gaot1_durability" / "durability.py",
            """
            # RULING: rollback-capture-always-restore-manually-2026-08-18
            # Capture is taken on every unit; restoring is a Guardian hand.
            MAX_FILES = 2000
            MAX_TOTAL_BYTES = 64_000_000
            MAX_FILE_BYTES = 8_000_000


            class BoundaryCapture:
                \"\"\"Capture files under a boundary, never partially.

                RULING: rollback-capture-always-restore-manually-2026-08-18
                \"\"\"
            """,
        )
        write(
            self.repo / "_warehouse" / "tools" / "gaot1_durability" / "anchor.py",
            """
            # RULING: root-of-trust-chain-plus-provider-2026-10-27
            WITNESS_CANISTER = "ic-canister"


            class CanisterAnchor:
                pass
            """,
        )
        write(
            self.repo / "factory" / "oracle" / "authenticity.py",
            '''
            def _seal(verdict, context):
                """Attach the identity."""
                # RULING: root-of-trust-chain-plus-provider-2026-10-27
                return verdict
            ''',
        )
        add_node(
            self.repo,
            rollback,
            strength=9,
            status="approved",
            tags="gaot1, rollback, durability, containment",
            binds=[
                "_warehouse/tools/gaot1_durability/durability.py::MAX_FILES",
                "_warehouse/tools/gaot1_durability/durability.py::BoundaryCapture",
            ],
        )
        add_node(
            self.repo,
            root,
            strength=10,
            tags="gaot, evidence, root-of-trust, non-repudiation",
            binds=[
                "_warehouse/tools/gaot1_durability/anchor.py::CanisterAnchor",
                "factory/oracle/authenticity.py::_seal",
            ],
        )

        report = check.check(self.repo, exclusions_path=None, controls_path=None)
        self.assertEqual(report.errors, ())
        self.assertEqual(report.by_outcome(check.MARKER_WITHOUT_NODE), ())
        self.assertEqual(report.by_outcome(check.NODE_WITHOUT_CODE), ())
        self.assertEqual(report.by_outcome(check.BINDING_UNDECLARED), ())
        self.assertEqual(report.marker_count, 4)
        self.assertTrue(report.ok)


MIGRATION_MD = Path(__file__).resolve().parent.parent / "MIGRATION.md"

#: Nodes the two runner call sites already carry (item 8: MIGRATION.md said "3
#: markers"; there are 6, and two of them are at the hand-off nodes' own call
#: sites in the runner).
RUNNER_SITES = [
    ("_warehouse/tools/gaot1/runner.py", 1841,
     "root-of-trust-chain-plus-provider-2026-10-27"),
    ("_warehouse/tools/gaot1/runner.py", 2100,
     "rollback-capture-always-restore-manually-2026-08-18"),
]


@unittest.skipUnless(MIGRATION_MD.is_file(), "MIGRATION.md not present")
class MigrationDocClaimTests(unittest.TestCase):
    """The doc's numbers are claims; a claim that is not asserted will rot."""

    def setUp(self):
        self.doc = MIGRATION_MD.read_text(encoding="utf-8")

    def cited_line(self, anchor: str) -> int:
        """The `**line N**` the doc states after `anchor`."""
        index = self.doc.index(anchor)
        match = re.search(r"\*\*line (\d+)\*\*", self.doc[index : index + 400])
        self.assertIsNotNone(match, f"no '**line N**' after {anchor!r}")
        return int(match.group(1))

    def assert_source_line(self, rel: str, lineno: int, accepted):
        path = REPO_ROOT / rel
        if not path.is_file():
            self.skipTest(f"{rel} not present")
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        self.assertLessEqual(lineno, len(lines), f"{rel} has only {len(lines)} lines")
        actual = lines[lineno - 1].strip()
        self.assertTrue(
            any(snippet in actual for snippet in accepted),
            f"{rel}:{lineno} is {actual!r}, expected one of {accepted}",
        )

    def test_the_doc_no_longer_claims_three_markers(self):
        self.assertNotIn("found 3 markers", self.doc)
        self.assertIn("6 marker", self.doc)

    def test_the_doc_names_the_two_live_runner_call_sites(self):
        for rel, lineno, _node in RUNNER_SITES:
            with self.subTest(f"{rel}:{lineno}"):
                self.assertIn(f"{Path(rel).name}:{lineno}", self.doc)

    def test_the_two_named_runner_sites_really_carry_those_markers(self):
        for rel, lineno, node in RUNNER_SITES:
            with self.subTest(f"{rel}:{lineno}"):
                path = REPO_ROOT / rel
                if not path.is_file():
                    self.skipTest(f"{rel} not present")
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                self.assertEqual(markers.parse_marker(lines[lineno - 1]), node)

    def test_capture_limits_are_at_the_cited_line(self):
        lineno = self.cited_line("**Site:** the capture-limit constants")
        # The number is the DOC's claim; assert_source_line below is the check that the
        # claim is true. Pinning a magic constant here just went stale the moment another
        # agent shifted durability.py, which is the defect this test exists to catch.
        self.assertGreater(lineno, 0, "MIGRATION.md cites no line number for the limits")
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/durability.py",
            lineno,
            ["MAX_FILES = 2000", "RULING: rollback-capture-always-restore-manually-2026-08-18"],
        )
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/durability.py", lineno + 1, ["MAX_TOTAL_BYTES"]
        )
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/durability.py", lineno + 2, ["MAX_FILE_BYTES"]
        )

    def test_boundary_capture_class_is_at_the_cited_line(self):
        lineno = self.cited_line("**Second site — recommended")
        self.assertGreater(lineno, 0, "MIGRATION.md cites no line for BoundaryCapture")
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/durability.py",
            lineno,
            ["class BoundaryCapture:"],
        )

    def test_canister_anchor_is_at_the_cited_line(self):
        lineno = self.cited_line("**Site:** `class CanisterAnchor(Anchor):`")
        self.assertGreater(lineno, 0, "MIGRATION.md cites no line for CanisterAnchor")
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/anchor.py",
            lineno,
            ["class CanisterAnchor(Anchor):"],
        )
        self.assertIn("line 47", self.doc)
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/anchor.py", 47, ["WITNESS_CANISTER"]
        )
        self.assertIn("line 166", self.doc)
        self.assert_source_line(
            "_warehouse/tools/gaot1_durability/anchor.py", 166, ["class LocalAnchor"]
        )

    def test_the_seal_decision_site_is_at_the_cited_line(self):
        lineno = self.cited_line("**Second site — the place the decision is actually made.**")
        self.assertEqual(lineno, 1159)
        self.assert_source_line(
            "factory/oracle/authenticity.py", lineno, ["def _seal("]
        )

    def test_every_cited_line_matches_its_quoted_symbol(self):
        # A line number and a quoted symbol that disagree is the drift this
        # class exists to catch; the quoted text alone parses either way.
        pairs = [
            (
                "**Site:** the capture-limit constants",
                "_warehouse/tools/gaot1_durability/durability.py",
                "MAX_FILES = 2000",
            ),
            (
                "**Second site — recommended",
                "_warehouse/tools/gaot1_durability/durability.py",
                "class BoundaryCapture:",
            ),
            (
                "**Site:** `class CanisterAnchor(Anchor):`",
                "_warehouse/tools/gaot1_durability/anchor.py",
                "class CanisterAnchor(Anchor):",
            ),
            (
                "**Second site — the place the decision is actually made.**",
                "factory/oracle/authenticity.py",
                "def _seal(",
            ),
        ]
        for anchor, rel, symbol in pairs:
            with self.subTest(rel):
                lineno = self.cited_line(anchor)
                path = REPO_ROOT / rel
                if not path.is_file():
                    self.skipTest(f"{rel} not present")
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                window = "\n".join(lines[lineno - 1 : lineno + 5])
                self.assertIn(symbol, window, f"{rel} around line {lineno}")


if __name__ == "__main__":
    unittest.main()
