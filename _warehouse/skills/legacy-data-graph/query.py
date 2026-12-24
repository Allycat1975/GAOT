"""
Knowledge Graph Query Interface
Usage: python query.py <db_path> [search_term] [--type NodeType] [--depth 1] [--limit 10] [--json]

Node types: File, Sheet, Cell, NamedRange, Table, Column, VBAModule, VBAFunction, Section
"""

import sys
import sqlite3
import json
import argparse
from pathlib import Path


def query_graph(db_path, search_term="", node_type=None, depth=1, limit=20):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    # Full-text search via FTS5, fall back to LIKE
    if search_term:
        try:
            if node_type:
                c.execute(
                    "SELECT id,label,type,properties,source_file FROM nodes_fts "
                    "WHERE nodes_fts MATCH ? AND type=? LIMIT ?",
                    (search_term, node_type, limit),
                )
            else:
                c.execute(
                    "SELECT id,label,type,properties,source_file FROM nodes_fts "
                    "WHERE nodes_fts MATCH ? LIMIT ?",
                    (search_term, limit),
                )
            rows = c.fetchall()
        except sqlite3.OperationalError:
            pattern = f"%{search_term}%"
            if node_type:
                c.execute(
                    "SELECT id,label,type,properties,source_file FROM nodes "
                    "WHERE (label LIKE ? OR properties LIKE ?) AND type=? LIMIT ?",
                    (pattern, pattern, node_type, limit),
                )
            else:
                c.execute(
                    "SELECT id,label,type,properties,source_file FROM nodes "
                    "WHERE label LIKE ? OR properties LIKE ? LIMIT ?",
                    (pattern, pattern, limit),
                )
            rows = c.fetchall()
    else:
        if node_type:
            c.execute(
                "SELECT id,label,type,properties,source_file FROM nodes "
                "WHERE type=? LIMIT ?",
                (node_type, limit),
            )
        else:
            c.execute(
                "SELECT id,label,type,properties,source_file FROM nodes LIMIT ?",
                (limit,),
            )
        rows = c.fetchall()

    results = []
    for row in rows:
        node_id, label, ntype, props_json, source_file = row
        props = json.loads(props_json) if props_json else {}

        result = {
            "id": node_id,
            "type": ntype,
            "label": label,
            "source_file": source_file,
            "properties": props,
            "neighbors": [],
        }

        if depth > 0:
            c.execute(
                """
                SELECT n.id, n.label, n.type, e.type, 'out'
                FROM edges e JOIN nodes n ON n.id=e.target_id WHERE e.source_id=?
                UNION ALL
                SELECT n.id, n.label, n.type, e.type, 'in'
                FROM edges e JOIN nodes n ON n.id=e.source_id WHERE e.target_id=?
                LIMIT 30
                """,
                (node_id, node_id),
            )
            for nb in c.fetchall():
                result["neighbors"].append({
                    "id": nb[0], "label": nb[1], "type": nb[2],
                    "relationship": nb[3], "direction": nb[4],
                })

        results.append(result)

    conn.close()
    return results


def summarise_graph(db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT type, COUNT(*) FROM nodes GROUP BY type ORDER BY COUNT(*) DESC")
    type_counts = c.fetchall()
    c.execute("SELECT COUNT(*) FROM nodes")
    total_nodes = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM edges")
    total_edges = c.fetchone()[0]
    c.execute("SELECT type, COUNT(*) FROM edges GROUP BY type ORDER BY COUNT(*) DESC LIMIT 10")
    edge_types = c.fetchall()
    conn.close()
    return {
        "total_nodes": total_nodes,
        "total_edges": total_edges,
        "node_types": dict(type_counts),
        "top_edge_types": dict(edge_types),
    }


SKIP_PROPS = {"code", "body", "content", "full_text", "formulas"}


def format_results(results, search_term="", node_type=None):
    if not results:
        qualifier = f" matching '{search_term}'" if search_term else ""
        type_q = f" of type {node_type}" if node_type else ""
        return f"No results found{qualifier}{type_q}."

    lines = [f"Found {len(results)} result(s):\n"]

    for r in results:
        lines.append(f"### [{r['type']}] {r['label']}")
        if r["source_file"]:
            lines.append(f"  file: {Path(r['source_file']).name}")
        lines.append(f"  id: {r['id']}")

        props = r["properties"]
        for k, v in props.items():
            if k in SKIP_PROPS or v is None or v == "" or v == []:
                continue
            if k in ("content", "body", "code") and isinstance(v, str):
                lines.append(f"  {k}: {v[:400]}…")
                continue
            if isinstance(v, (list, dict)):
                vs = json.dumps(v)[:400]
            else:
                vs = str(v)[:400]
            lines.append(f"  {k}: {vs}")

        # Long-form content excerpt
        for k in ("formula", "body", "code", "content"):
            val = props.get(k, "")
            if val and k not in {kk for kk, _ in props.items() if kk not in SKIP_PROPS}:
                lines.append(f"  {k} excerpt: {str(val)[:600]}")

        if r["neighbors"]:
            lines.append(f"  connections ({len(r['neighbors'])}):")
            for nb in r["neighbors"][:10]:
                arrow = "→" if nb["direction"] == "out" else "←"
                lines.append(f"    {arrow} {nb['relationship']}  [{nb['type']}] {nb['label']}")
            if len(r["neighbors"]) > 10:
                lines.append(f"    … and {len(r['neighbors']) - 10} more")

        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Query the legacy data knowledge graph")
    parser.add_argument("db_path", help="Path to graph.db")
    parser.add_argument("search", nargs="?", default="", help="Search term (FTS5 or LIKE)")
    parser.add_argument("--type", "-t", dest="node_type",
                        help="Filter by node type: File|Sheet|Cell|NamedRange|Table|Column|VBAModule|VBAFunction|Section")
    parser.add_argument("--depth", type=int, default=1,
                        help="Neighbour depth 0=none, 1=direct (default: 1)")
    parser.add_argument("--limit", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of formatted text")
    parser.add_argument("--summary", action="store_true", help="Print graph summary stats")
    args = parser.parse_args()

    db_path = Path(args.db_path)
    if not db_path.exists():
        print(f"ERROR: Database not found: {db_path}")
        sys.exit(1)

    if args.summary:
        stats = summarise_graph(db_path)
        print(json.dumps(stats, indent=2) if args.json else
              "\n".join([f"Nodes: {stats['total_nodes']}  Edges: {stats['total_edges']}", ""] +
                        [f"  {t:<18} {n}" for t, n in stats["node_types"].items()] + [""] +
                        ["Edge types:"] +
                        [f"  {t:<30} {n}" for t, n in stats["top_edge_types"].items()]))
        return

    results = query_graph(db_path, args.search, args.node_type, args.depth, args.limit)

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print(format_results(results, args.search, args.node_type))


if __name__ == "__main__":
    main()
