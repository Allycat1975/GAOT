"""Read-only conversation-graph index/filesystem invariant."""
from __future__ import annotations

import re
from pathlib import Path


NODE_TYPES = ("decisions", "context", "insights", "methods", "lessons")
LINK_RE = re.compile(r"\((decisions|context|insights|methods|lessons)/([A-Za-z0-9._-]+)\.md\)")


def inspect_graph(root: Path) -> dict:
    graph = root.resolve() / "_warehouse/knowledge/conversation_graph"
    index_path = graph / "CONVERSATION_GRAPH_INDEX.md"
    if not index_path.exists():
        return {"status": "blocked", "reason": "CONVERSATION_GRAPH_INDEX.md is absent"}
    index = index_path.read_text(encoding="utf-8", errors="replace")
    files = []
    for node_type in NODE_TYPES:
        files.extend(
            (node_type, path.stem, path)
            for path in sorted((graph / node_type).glob("*.md"))
            if (graph / node_type).exists()
        )
    direct = {f"{match.group(1)}/{match.group(2)}" for match in LINK_RE.finditer(index)}
    on_disk = {f"{node_type}/{slug}" for node_type, slug, _ in files}
    subindexes = [item for item in files if item[1].endswith("-INDEX") and f"{item[0]}/{item[1]}" in direct]
    subindex_text = {f"{item[0]}/{item[1]}": item[2].read_text(encoding="utf-8", errors="replace") for item in subindexes}
    unindexed = []
    via_subindex = []
    for node_type, slug, _path in files:
        key = f"{node_type}/{slug}"
        if key in direct:
            continue
        if any(re.search(rf"(?<![\w-]){re.escape(slug)}(?![\w-])", content) for content in subindex_text.values()):
            via_subindex.append(f"{key}.md")
        else:
            unindexed.append(f"{key}.md")
    broken = sorted(f"{key}.md" for key in direct if key not in on_disk)
    claimed_match = re.search(r"total_nodes:\s*(\d+)", index)
    total_mismatch = None
    if not claimed_match or int(claimed_match.group(1)) != len(files):
        total_mismatch = {
            "claimed": int(claimed_match.group(1)) if claimed_match else None,
            "actual": len(files),
        }
    return {
        "status": "healthy" if not unindexed and not broken and total_mismatch is None else "blocked",
        "total_on_disk": len(files),
        "direct_links": len(direct),
        "via_subindex": sorted(via_subindex),
        "unindexed": sorted(unindexed),
        "broken_links": broken,
        "total_nodes_mismatch": total_mismatch,
    }
