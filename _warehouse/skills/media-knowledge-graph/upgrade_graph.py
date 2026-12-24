"""
Upgrade an existing media knowledge graph in place with:
- TranscriptChunk nodes derived from stored transcript segments
- Stateful analysis nodes for Transcript and Webpage content

Usage:
  python upgrade_graph.py path/to/graph.db
  python upgrade_graph.py path/to/graph.db --all-registry
"""

import argparse
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from ingest import (
    ANALYSIS_PATTERNS,
    build_transcript_chunks,
    canonicalize_url,
    clean_caption_text,
    infer_project_context,
    load_project_profiles,
    stable_hash,
    slugify,
)


STATE_TYPES = ("Insight", "Claim", "Decision", "Risk", "Recommendation")
MANAGED_TYPES = ("TranscriptChunk",) + STATE_TYPES


def parse_json(text, default):
    try:
        return json.loads(text) if text else default
    except json.JSONDecodeError:
        return default


def load_review_lookup(graph_path):
    graph_path = Path(graph_path).resolve()
    workspace_dir = graph_path.parent.parent
    # Highest-precedence source first. The review UI writes reviewed_tabs.json
    # into 03_review/, so that must be searched before falling back to the
    # heuristic tagger output in 02_tagging/. setdefault keeps the first match,
    # so human review is never overwritten by machine-generated tags.
    candidates = (
        workspace_dir / "03_review" / "reviewed_tabs.json",
        workspace_dir / "02_tagging" / "reviewed_tabs.json",
        workspace_dir / "02_tagging" / "tagged_tabs.json",
    )
    lookup = {}
    for path in candidates:
        if not path.exists():
            continue
        rows = parse_json(path.read_text(encoding="utf-8", errors="replace"), [])
        for row in rows:
            url = row.get("url", "")
            if not url:
                continue
            canonical = canonicalize_url(url)
            lookup.setdefault(canonical, row)
            lookup.setdefault(url, row)
    return lookup


def review_record_for_url(review_lookup, source_url):
    if not source_url:
        return None
    canonical = canonicalize_url(source_url)
    return review_lookup.get(canonical) or review_lookup.get(source_url)


def load_registry_graphs(registry_path):
    path = Path(registry_path)
    if not path.exists():
        return []
    payload = parse_json(path.read_text(encoding="utf-8", errors="replace"), {"graphs": []})
    graphs = []
    for item in payload.get("graphs", []):
        if not item.get("enabled"):
            continue
        if item.get("trust") == "untrusted":
            continue
        graph_path = Path(item["path"])
        if not graph_path.is_absolute():
            graph_path = Path.cwd() / graph_path
        if graph_path.exists():
            graphs.append(graph_path.resolve())
    return graphs


def delete_managed_children(conn, parent_id):
    c = conn.cursor()
    placeholders = ",".join("?" for _ in MANAGED_TYPES)
    c.execute(
        f"SELECT n.id FROM edges e "
        f"JOIN nodes n ON n.id=e.target_id "
        f"WHERE e.source_id=? AND e.type IN ('HAS_CHUNK','HAS_STATE') AND n.type IN ({placeholders})",
        (parent_id, *MANAGED_TYPES),
    )
    child_ids = [row[0] for row in c.fetchall()]
    if not child_ids:
        return 0
    child_placeholders = ",".join("?" for _ in child_ids)
    c.execute(f"DELETE FROM edges WHERE source_id=? AND target_id IN ({child_placeholders})", (parent_id, *child_ids))
    c.execute(f"DELETE FROM edges WHERE source_id IN ({child_placeholders}) OR target_id IN ({child_placeholders})", child_ids * 2)
    c.execute(f"DELETE FROM nodes WHERE id IN ({child_placeholders})", child_ids)
    c.execute(f"DELETE FROM nodes_fts WHERE id IN ({child_placeholders})", child_ids)
    return len(child_ids)


def insert_node(conn, node_id, node_type, label, properties, source_url, created_at):
    payload = json.dumps(properties, ensure_ascii=False)
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO nodes VALUES(?,?,?,?,?,?)",
        (node_id, node_type, label, payload, source_url, created_at),
    )
    c.execute(
        "INSERT OR REPLACE INTO nodes_fts VALUES(?,?,?,?,?)",
        (node_id, label, node_type, payload, source_url or ""),
    )


def insert_edge(conn, edge_id, source_id, target_id, edge_type, properties=None):
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO edges VALUES(?,?,?,?,?)",
        (edge_id, source_id, target_id, edge_type, json.dumps(properties or {}, ensure_ascii=False)),
    )


def build_state_records(text, source_label, source_url, source_node_id, created_at, project_context=None):
    lower = (text or "").lower()
    records = []
    for pattern in ANALYSIS_PATTERNS:
        matched = [term for term in pattern["triggers"] if term in lower]
        if not matched:
            continue
        state_key = f"{pattern['kind'].lower()}::{slugify(source_label, 40)}::{pattern['key']}"
        node_id = stable_hash([source_node_id, state_key])
        properties = {
            "summary": pattern["summary"],
            "state_key": state_key,
            "state_status": "active",
            "state_version": 1,
            "state_variables": pattern["variables"],
            "state_triggers": matched,
            "state_inputs_hash": stable_hash([source_url, pattern["key"], *matched]),
            "source_label": source_label,
            "upgrade_source": "upgrade_graph",
        }
        if project_context:
            properties.update(project_context)
        records.append({
            "node_id": node_id,
            "node_type": pattern["kind"],
            "label": pattern["label"],
            "properties": properties,
            "source_url": source_url,
            "created_at": created_at,
            "edge_id": stable_hash([source_node_id, node_id, "HAS_STATE"]),
        })
    return records


def transcript_source_url(props, fallback):
    return props.get("video_url") or props.get("source_url") or fallback or ""


def transcript_title(props, fallback_label):
    return props.get("video_title") or fallback_label.replace("Transcript — ", "").replace("Transcript â€” ", "")


def upgrade_transcripts(conn, graph_path, review_lookup, project_profiles):
    c = conn.cursor()
    c.execute("SELECT id,label,properties,source_url,created_at FROM nodes WHERE type='Transcript'")
    rows = c.fetchall()
    stats = {"transcripts_seen": 0, "chunks_added": 0, "states_added": 0, "children_removed": 0}
    for node_id, label, props_json, source_url, created_at in rows:
        stats["transcripts_seen"] += 1
        props = parse_json(props_json, {})
        segments = props.get("segments", [])
        full_text = clean_caption_text(props.get("full_text", ""))
        src_url = transcript_source_url(props, source_url)
        title = transcript_title(props, label)
        review_record = review_record_for_url(review_lookup, src_url)
        state_text = " ".join(part for part in [full_text, props.get("video_title", ""), props.get("description", "")] if part)
        project_context = infer_project_context(
            state_text,
            source_label=title,
            source_url=src_url,
            manual_record=review_record,
            project_profiles=project_profiles,
        )

        stats["children_removed"] += delete_managed_children(conn, node_id)

        if segments:
            chunks = build_transcript_chunks(segments)
            for idx, chunk in enumerate(chunks, start=1):
                chunk_id = stable_hash([node_id, "chunk", idx, chunk["start_seconds"], chunk["end_seconds"]])
                chunk_props = {
                    "video_title": title,
                    "video_url": src_url,
                    "chunk_index": idx,
                    "start_seconds": chunk["start_seconds"],
                    "end_seconds": chunk["end_seconds"],
                    "start_formatted": chunk["start_formatted"],
                    "end_formatted": chunk["end_formatted"],
                    "text": chunk["text"],
                    "word_count": chunk["word_count"],
                    "segment_count": chunk["segment_count"],
                    "state_inputs_hash": stable_hash([src_url, idx, chunk["text"][:300]]),
                    "upgrade_source": "upgrade_graph",
                }
                chunk_props.update(project_context)
                insert_node(
                    conn,
                    chunk_id,
                    "TranscriptChunk",
                    f"{title[:56]} @ {chunk['start_formatted']}",
                    chunk_props,
                    src_url,
                    created_at,
                )
                insert_edge(conn, stable_hash([node_id, chunk_id, "HAS_CHUNK"]), node_id, chunk_id, "HAS_CHUNK")
                stats["chunks_added"] += 1

        state_records = build_state_records(
            state_text,
            title,
            src_url,
            node_id,
            created_at,
            project_context=project_context,
        )
        for record in state_records:
            insert_node(
                conn,
                record["node_id"],
                record["node_type"],
                record["label"],
                record["properties"],
                record["source_url"],
                record["created_at"],
            )
            insert_edge(conn, record["edge_id"], node_id, record["node_id"], "HAS_STATE")
            stats["states_added"] += 1

    conn.commit()
    return stats


def webpage_source_label(label, props):
    return props.get("title") or label


def upgrade_webpages(conn, graph_path, review_lookup, project_profiles):
    c = conn.cursor()
    c.execute("SELECT id,label,properties,source_url,created_at FROM nodes WHERE type='Webpage'")
    rows = c.fetchall()
    stats = {"webpages_seen": 0, "states_added": 0, "children_removed": 0}
    for node_id, label, props_json, source_url, created_at in rows:
        stats["webpages_seen"] += 1
        props = parse_json(props_json, {})
        body_text = clean_caption_text(props.get("body_text", ""))
        meta = clean_caption_text(" ".join([
            props.get("title", ""),
            props.get("meta_description", ""),
            props.get("og_title", ""),
            props.get("keywords", ""),
        ]))
        state_text = " ".join(part for part in [meta, body_text] if part)
        if not state_text.strip():
            continue

        stats["children_removed"] += delete_managed_children(conn, node_id)
        src_url = props.get("canonical_url") or props.get("url") or source_url or ""
        source_label = webpage_source_label(label, props)
        review_record = review_record_for_url(review_lookup, src_url)
        project_context = infer_project_context(
            state_text,
            source_label=source_label,
            source_url=src_url,
            manual_record=review_record,
            project_profiles=project_profiles,
        )
        state_records = build_state_records(
            state_text,
            source_label,
            src_url,
            node_id,
            created_at,
            project_context=project_context,
        )
        for record in state_records:
            insert_node(
                conn,
                record["node_id"],
                record["node_type"],
                record["label"],
                record["properties"],
                record["source_url"],
                record["created_at"],
            )
            insert_edge(conn, record["edge_id"], node_id, record["node_id"], "HAS_STATE")
            stats["states_added"] += 1

    conn.commit()
    return stats


def upgrade_source_nodes(conn, review_lookup, project_profiles):
    """Apply operator routing to the top-level Video / Webpage nodes.

    Routing previously reached only child chunk and state nodes, so querying a
    project returned fragments rather than the sources they came from. This
    lifts the same project context onto the parent node a human actually
    thinks in terms of.
    """
    c = conn.cursor()
    c.execute(
        "SELECT id,label,properties,source_url FROM nodes WHERE type IN ('Video','Webpage')"
    )
    rows = c.fetchall()
    stats = {"sources_seen": 0, "sources_routed": 0}
    for node_id, label, props_json, source_url in rows:
        stats["sources_seen"] += 1
        props = parse_json(props_json, {})
        src_url = props.get("url") or source_url or ""
        review_record = review_record_for_url(review_lookup, src_url)
        if not review_record:
            continue
        text = " ".join(
            str(props.get(key, "") or "")
            for key in ("description", "video_title", "title", "summary")
        )
        project_context = infer_project_context(
            text,
            source_label=label or "",
            source_url=src_url,
            manual_record=review_record,
            project_profiles=project_profiles,
        )
        props.update(project_context)
        c.execute(
            "UPDATE nodes SET properties=? WHERE id=?",
            (json.dumps(props, ensure_ascii=False), node_id),
        )
        if project_context.get("project_primary"):
            stats["sources_routed"] += 1
    conn.commit()
    return stats


def summarise_counts(conn):
    c = conn.cursor()
    c.execute(
        "SELECT type,COUNT(*) FROM nodes WHERE type IN ('TranscriptChunk','Insight','Claim','Decision','Risk','Recommendation') "
        "GROUP BY type ORDER BY type"
    )
    return dict(c.fetchall())


def upgrade_graph(graph_path):
    graph_path = Path(graph_path).resolve()
    review_lookup = load_review_lookup(graph_path)
    project_profiles = load_project_profiles()
    conn = sqlite3.connect(graph_path)
    try:
        transcript_stats = upgrade_transcripts(conn, graph_path, review_lookup, project_profiles)
        webpage_stats = upgrade_webpages(conn, graph_path, review_lookup, project_profiles)
        source_stats = upgrade_source_nodes(conn, review_lookup, project_profiles)
        counts = summarise_counts(conn)
    finally:
        conn.close()
    return {
        "graph": str(graph_path),
        "transcripts_seen": transcript_stats["transcripts_seen"],
        "webpages_seen": webpage_stats["webpages_seen"],
        "sources_seen": source_stats["sources_seen"],
        "sources_routed": source_stats["sources_routed"],
        "chunks_added": transcript_stats["chunks_added"],
        "states_added": transcript_stats["states_added"] + webpage_stats["states_added"],
        "children_removed": transcript_stats["children_removed"] + webpage_stats["children_removed"],
        "counts": counts,
    }


def main():
    parser = argparse.ArgumentParser(description="Upgrade existing graph.db files with state/chunk nodes")
    parser.add_argument("graph", nargs="?", help="Path to graph.db")
    parser.add_argument("--all-registry", action="store_true", help="Upgrade all enabled non-untrusted graphs from the registry")
    parser.add_argument(
        "--registry",
        default=str(Path(__file__).resolve().parent / "graph_registry.json"),
        help="Path to the graph registry JSON",
    )
    args = parser.parse_args()

    targets = []
    if args.all_registry:
        targets.extend(load_registry_graphs(args.registry))
    if args.graph:
        targets.append(Path(args.graph).resolve())

    deduped = []
    seen = set()
    for target in targets:
        if str(target) not in seen and Path(target).exists():
            seen.add(str(target))
            deduped.append(Path(target))

    if not deduped:
        print("ERROR: No graphs selected for upgrade.")
        sys.exit(1)

    reports = [upgrade_graph(target) for target in deduped]
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
