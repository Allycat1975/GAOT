"""Tests for nodes.py — reading decision nodes as records."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nodes  # noqa: E402
from support import add_node, decisions_dir, make_repo, write  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]
REAL_DECISIONS = (
    REPO_ROOT / "_warehouse" / "knowledge" / "conversation_graph" / "decisions"
)


class FrontmatterTests(unittest.TestCase):
    def test_parses_scalars(self):
        node = nodes.parse_node_text(
            """---
name: some-node
type: decision
strength: 9
date: 2026-10-27
status: approved
---

# Title
"""
        )
        self.assertEqual(node.name, "some-node")
        self.assertEqual(node.node_type, "decision")
        self.assertEqual(node.strength, 9)
        self.assertEqual(node.date, "2026-10-27")
        self.assertEqual(node.status, "approved")

    def test_strength_is_an_int(self):
        node = nodes.parse_node_text("---\nname: n\nstrength: 10\n---\n")
        self.assertIsInstance(node.strength, int)

    def test_quoted_scalars_are_unquoted(self):
        node = nodes.parse_node_text("---\nname: 'n'\nstatus: \"resolved\"\n---\n")
        self.assertEqual(node.name, "n")
        self.assertEqual(node.status, "resolved")

    def test_flow_style_tags(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags: [gaot, rollback, durability]\n---\n"
        )
        self.assertEqual(node.tags, ("gaot", "rollback", "durability"))

    def test_block_style_tags(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags:\n  - gaot\n  - rollback\n---\n"
        )
        self.assertEqual(node.tags, ("gaot", "rollback"))

    def test_inline_comment_is_stripped_from_scalar(self):
        node = nodes.parse_node_text(
            "---\nname: n\nstrength: 9  # high\nstatus: resolved # done\n---\n"
        )
        self.assertEqual(node.strength, 9)
        self.assertEqual(node.status, "resolved")

    def test_body_is_preserved(self):
        node = nodes.parse_node_text(
            "---\nname: n\n---\n\n# Title\n\nA body sentence.\n"
        )
        self.assertIn("A body sentence.", node.body)

    def test_file_without_frontmatter_is_skipped(self):
        self.assertIsNone(nodes.parse_node_text("# Just a note\n"))

    def test_frontmatter_without_name_is_skipped(self):
        self.assertIsNone(nodes.parse_node_text("---\ntype: decision\n---\nbody\n"))

    def test_unterminated_frontmatter_is_skipped(self):
        self.assertIsNone(nodes.parse_node_text("---\nname: n\nbody with no close\n"))

    def test_unknown_keys_are_kept_in_frontmatter(self):
        node = nodes.parse_node_text("---\nname: n\nrelevance: [a, b]\n---\n")
        self.assertIn("relevance", node.frontmatter)


class BindsTests(unittest.TestCase):
    def test_binds_absent_is_empty_and_not_an_error(self):
        node = nodes.parse_node_text("---\nname: n\nstrength: 9\n---\nbody\n")
        self.assertEqual(node.binds, ())
        self.assertFalse(node.declares_binds)

    def test_binds_block_list_with_symbol(self):
        node = nodes.parse_node_text(
            "---\nname: n\nbinds:\n"
            "  - _warehouse/tools/x.py::BoundaryCapture\n"
            "---\n"
        )
        self.assertEqual(len(node.binds), 1)
        self.assertEqual(node.binds[0].path, "_warehouse/tools/x.py")
        self.assertEqual(node.binds[0].symbol, "BoundaryCapture")
        self.assertTrue(node.declares_binds)

    def test_binds_flow_list(self):
        node = nodes.parse_node_text(
            "---\nname: n\nbinds: [a/b.py::foo, c/d.py::bar]\n---\n"
        )
        self.assertEqual([b.path for b in node.binds], ["a/b.py", "c/d.py"])
        self.assertEqual([b.symbol for b in node.binds], ["foo", "bar"])

    def test_binds_path_without_symbol(self):
        node = nodes.parse_node_text("---\nname: n\nbinds:\n  - a/b.py\n---\n")
        self.assertEqual(node.binds[0].path, "a/b.py")
        self.assertIsNone(node.binds[0].symbol)

    def test_binds_records_the_line_of_each_entry(self):
        node = nodes.parse_node_text(
            "---\nname: n\nbinds:\n  - a.py::one\n  - b.py::two\n---\n"
        )
        self.assertEqual([b.line for b in node.binds], [4, 5])

    def test_binds_entries_tolerate_windows_separators(self):
        node = nodes.parse_node_text(
            "---\nname: n\nbinds:\n  - a\\b.py::foo\n---\n"
        )
        self.assertEqual(node.binds[0].path, "a/b.py")

    def test_unknown_binds_type_does_not_crash(self):
        node = nodes.parse_node_text("---\nname: n\nbinds:\n---\n")
        self.assertEqual(node.binds, ())


class LoadTreeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = make_repo(Path(self._tmp.name))
        self.dir = decisions_dir(self.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def test_loads_multiple_nodes_keyed_by_name(self):
        add_node(self.repo, "node-a")
        add_node(self.repo, "node-b")
        loaded = nodes.load_nodes(self.dir, root=self.repo)
        self.assertEqual(sorted(loaded), ["node-a", "node-b"])

    def test_node_path_is_repo_relative(self):
        add_node(self.repo, "node-a")
        loaded = nodes.load_nodes(self.dir, root=self.repo)
        self.assertEqual(
            loaded["node-a"].path,
            "_warehouse/knowledge/conversation_graph/decisions/node-a.md",
        )

    def test_non_markdown_files_ignored(self):
        add_node(self.repo, "node-a")
        write(self.dir / "notes.txt", "not a node")
        self.assertEqual(sorted(nodes.load_nodes(self.dir, root=self.repo)), ["node-a"])

    def test_subdirectories_are_not_scanned(self):
        add_node(self.repo, "node-a")
        write(self.dir / "_drafts" / "node-b.md", "---\nname: node-b\n---\n")
        self.assertEqual(sorted(nodes.load_nodes(self.dir, root=self.repo)), ["node-a"])

    def test_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            nodes.load_nodes(self.repo / "nope", root=self.repo)

    def test_high_strength_helper(self):
        add_node(self.repo, "node-a", strength=9)
        add_node(self.repo, "node-b", strength=8)
        loaded = nodes.load_nodes(self.dir, root=self.repo)
        self.assertTrue(loaded["node-a"].is_high_strength)
        self.assertFalse(loaded["node-b"].is_high_strength)


class ControlIndicatorTests(unittest.TestCase):
    def test_control_tag_is_an_indicator(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags: [governance, controls]\nstrength: 9\n---\nbody\n"
        )
        self.assertTrue(nodes.control_indicators(node))

    def test_fail_closed_body_is_an_indicator(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags: [harness-design]\nstrength: 9\n---\n"
            "The binding must fail closed.\n"
        )
        self.assertTrue(nodes.control_indicators(node))

    def test_naming_node_has_no_indicator(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags: [naming, identity]\nstrength: 9\n---\n"
            "The holding entity is called Genesis Holdings.\n"
        )
        self.assertEqual(nodes.control_indicators(node), ())

    def test_indicator_reasons_are_named(self):
        node = nodes.parse_node_text(
            "---\nname: n\ntags: [rollback]\nstrength: 9\n---\nNever automatic.\n"
        )
        reasons = nodes.control_indicators(node)
        self.assertTrue(any("rollback" in r for r in reasons))


@unittest.skipUnless(REAL_DECISIONS.is_dir(), "real decision corpus not present")
class RealCorpusTests(unittest.TestCase):
    def test_every_node_file_parses_with_a_name(self):
        loaded = nodes.load_nodes(REAL_DECISIONS, root=REPO_ROOT)
        self.assertGreater(len(loaded), 300)
        for name, node in loaded.items():
            self.assertEqual(name, node.name)
            self.assertTrue(node.name)

    def test_matches_pyyaml_for_the_fields_we_read(self):
        try:
            import yaml
        except ImportError:  # pragma: no cover - PyYAML is present on this host
            self.skipTest("PyYAML unavailable")
        loaded = nodes.load_nodes(REAL_DECISIONS, root=REPO_ROOT)
        checked = 0
        unparseable = 0
        for path in sorted(REAL_DECISIONS.glob("*.md")):
            text = path.read_text(encoding="utf-8", errors="replace")
            if not text.startswith("---"):
                continue
            end = text.find("\n---", 3)
            try:
                meta = yaml.safe_load(text[3:end]) or {}
            except yaml.YAMLError:
                # some historical nodes carry invalid YAML; not this tool's job
                unparseable += 1
                continue
            if not isinstance(meta, dict):
                unparseable += 1
                continue
            name = meta.get("name")
            if not name:
                continue
            node = nodes.parse_node_file(path, REPO_ROOT)
            self.assertIsNotNone(node, path.name)
            self.assertEqual(node.name, str(name), path.name)
            self.assertEqual(node.strength, meta.get("strength"), path.name)
            self.assertEqual(node.status, meta.get("status"), path.name)
            self.assertEqual(
                str(node.date) if node.date is not None else None,
                str(meta["date"]) if meta.get("date") is not None else None,
                path.name,
            )
            self.assertEqual(list(node.tags), list(meta.get("tags") or []), path.name)
            checked += 1
        # Most of this corpus is *not* valid YAML: `related: [[a]], [[b]]` wiki
        # links break a flow sequence. Cross-checking is therefore limited to the
        # minority that PyYAML accepts; the rest is covered by the parser tests.
        self.assertGreater(checked, 50)
        self.assertGreater(unparseable, 0)

    def test_duplicate_node_names_are_reported_not_silently_merged(self):
        # The corpus does contain a duplicate name; the tool must be able to say so.
        found = nodes.load_node_files(REAL_DECISIONS, root=REPO_ROOT)
        names = [n.name for n in found]
        self.assertGreater(len(names), len(set(names)))

    def test_every_declared_bind_in_the_corpus_resolves(self):
        """Was: "no node declares binds yet" — a snapshot of the gap, which became a lie the
        moment the first real binding landed (`corpus-legacy-verdict-tier-2026-10-27`), and
        which would have punished the doctrine it was documenting.

        A snapshot is not a property. The property is that every declared binding resolves
        against the code it names: a `binds:` entry pointing at a symbol that has been
        renamed or deleted is the drift this tool exists to catch, and it is checkable no
        matter how many bindings the corpus grows.
        """
        loaded = nodes.load_nodes(REAL_DECISIONS, root=REPO_ROOT)
        bound = [n for n in loaded.values() if n.declares_binds]
        for node in bound:
            for binding in node.binds:
                resolved, detail = nodes.resolve_binding(REPO_ROOT, binding)
                self.assertTrue(
                    resolved,
                    f"{node.name} declares {binding.path}::{binding.symbol} but it does not "
                    f"resolve: {detail}",
                )


if __name__ == "__main__":
    unittest.main()
