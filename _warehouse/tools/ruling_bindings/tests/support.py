"""Fixture helpers for the ruling_bindings tests.

Builds throwaway repos on disk so the tests exercise real file scanning,
real frontmatter parsing and real path checks. No mocking of the filesystem.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

NODE_TEMPLATE = """---
name: {name}
type: decision
tags: [{tags}]
strength: {strength}
date: 2026-10-27
status: {status}
{binds}---

# {name}

Body of the node.
"""


def write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content), encoding="utf-8")
    return path


def make_repo(tmp: Path) -> Path:
    """Create an empty repo skeleton with the decisions directory."""
    (tmp / "_warehouse" / "knowledge" / "conversation_graph" / "decisions").mkdir(
        parents=True, exist_ok=True
    )
    return tmp


def decisions_dir(repo: Path) -> Path:
    return repo / "_warehouse" / "knowledge" / "conversation_graph" / "decisions"


def add_node(
    repo: Path,
    name: str,
    *,
    strength: int = 5,
    status: str = "resolved",
    tags: str = "governance",
    binds: list[str] | None = None,
    body: str | None = None,
) -> Path:
    """Write a decision node. `binds` entries take the path::symbol form."""
    binds_block = ""
    if binds:
        binds_block = "binds:\n" + "".join(f"  - {b}\n" for b in binds)
    text = NODE_TEMPLATE.format(
        name=name, tags=tags, strength=strength, status=status, binds=binds_block
    )
    if body is not None:
        text += "\n" + textwrap.dedent(body)
    return write(decisions_dir(repo) / f"{name}.md", text)
