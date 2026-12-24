"""
Media Knowledge Graph — Query Interface
Usage: python query.py <db_path> [search_term] [--type NodeType] [--depth 1] [--limit 10]

Node types: Source, Playlist, BookmarkFolder, Video, Webpage,
            Transcript, TranscriptChunk, Chapter, Frame, Section, Topic,
            Insight, Claim, Decision, Risk, Recommendation
"""

import sys
import sqlite3
import json
import argparse
import re
from pathlib import Path


SEARCH_STOP = {
    "a", "an", "and", "are", "at", "be", "by", "do", "does", "for", "from",
    "general", "how", "i", "in", "influence", "is", "it", "its", "magic",
    "of", "on", "or", "should", "the", "their", "them", "they", "this",
    "to", "us", "we", "what", "with",
}

TYPE_WEIGHTS = {
    "Decision": 8,
    "Recommendation": 7,
    "Insight": 6,
    "Risk": 6,
    "Claim": 5,
    "TranscriptChunk": 4,
    "Chapter": 3,
    "Webpage": 2,
    "Video": 2,
    "Transcript": 1,
    "Section": 1,
}

SKIP = {
    "full_text", "body_text", "segments", "visual_description",
    "description", "outbound_links", "images_with_alt", "headings", "code",
}

EXCERPT_KEYS = ("summary", "text", "visual_description", "full_text", "body_text", "description")


def tokenize_search(text):
    terms = []
    for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9_\-]+", text.lower()):
        if len(token) < 3:
            continue
        if token in SEARCH_STOP:
            continue
        terms.append(token)
    seen = []
    for token in terms:
        if token not in seen:
            seen.append(token)
    return seen


def build_match_expression(search_term):
    terms = tokenize_search(search_term)
    if not terms:
        cleaned = search_term.strip().strip('"')
        return f'"{cleaned}"' if cleaned else ""
    return " OR ".join(f"{term}*" for term in terms[:10])


def rank_results(rows):
    ranked = []
    for row in rows:
        node_id, label, ntype, props_json, source_url, raw_rank = row
        props = json.loads(props_json) if props_json else {}
        ranked.append({
            "id": node_id,
            "type": ntype,
            "label": label,
            "source_url": source_url,
            "properties": props,
            "rank": raw_rank if raw_rank is not None else 999999,
            "neighbors": [],
        })
    ranked.sort(key=lambda item: (-TYPE_WEIGHTS.get(item["type"], 0), item["rank"], item["label"]))
    return ranked


def query_graph(db_path, search_term="", node_type=None, depth=1, limit=20):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    if search_term:
        match_expr = build_match_expression(search_term)
        try:
            if node_type:
                c.execute(
                    "SELECT id,label,type,properties,source_url,bm25(nodes_fts) "
                    "FROM nodes_fts WHERE nodes_fts MATCH ? AND type=? LIMIT ?",
                    (match_expr, node_type, max(limit * 6, limit)),
                )
            else:
                c.execute(
                    "SELECT id,label,type,properties,source_url,bm25(nodes_fts) "
                    "FROM nodes_fts WHERE nodes_fts MATCH ? LIMIT ?",
                    (match_expr, max(limit * 6, limit)),
                )
            rows = c.fetchall()
        except sqlite3.OperationalError:
            pat = f"%{search_term}%"
            if node_type:
                c.execute(
                    "SELECT id,label,type,properties,source_url,0 FROM nodes "
                    "WHERE (label LIKE ? OR properties LIKE ?) AND type=? LIMIT ?",
                    (pat, pat, node_type, limit),
                )
            else:
                c.execute(
                    "SELECT id,label,type,properties,source_url,0 FROM nodes "
                    "WHERE label LIKE ? OR properties LIKE ? LIMIT ?",
                    (pat, pat, limit),
                )
            rows = c.fetchall()
    else:
        if node_type:
            c.execute(
                "SELECT id,label,type,properties,source_url,0 FROM nodes WHERE type=? LIMIT ?",
                (node_type, limit),
            )
        else:
            c.execute("SELECT id,label,type,properties,source_url,0 FROM nodes LIMIT ?", (limit,))
        rows = c.fetchall()

    results = rank_results(rows)[:limit]

    if depth > 0:
        for result in results:
            c.execute(
                """SELECT n.id,n.label,n.type,e.type,'out'
                   FROM edges e JOIN nodes n ON n.id=e.target_id WHERE e.source_id=?
                   UNION ALL
                   SELECT n.id,n.label,n.type,e.type,'in'
                   FROM edges e JOIN nodes n ON n.id=e.source_id WHERE e.target_id=?
                   LIMIT 40""",
                (result["id"], result["id"]),
            )
            for nb in c.fetchall():
                result["neighbors"].append({
                    "id": nb[0],
                    "label": nb[1],
                    "type": nb[2],
                    "relationship": nb[3],
                    "direction": nb[4],
                })

    conn.close()
    return results


def summarise(db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT type,COUNT(*) FROM nodes GROUP BY type ORDER BY COUNT(*) DESC")
    types = c.fetchall()
    c.execute("SELECT COUNT(*) FROM nodes")
    total_n = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM edges")
    total_e = c.fetchone()[0]
    c.execute("SELECT type,COUNT(*) FROM edges GROUP BY type ORDER BY COUNT(*) DESC LIMIT 12")
    etypes = c.fetchall()
    c.execute("SELECT label,properties FROM nodes WHERE type='Video' ORDER BY rowid DESC LIMIT 5")
    recent = c.fetchall()
    conn.close()
    return {
        "total_nodes": total_n,
        "total_edges": total_e,
        "node_types": dict(types),
        "top_edge_types": dict(etypes),
        "recent_videos": [
            {"title": r[0], "channel": json.loads(r[1] or "{}").get("channel", "")}
            for r in recent
        ],
    }


def top_topics(db_path, limit=30):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute(
        "SELECT label,json_extract(properties,'$.mention_count') as cnt "
        "FROM nodes WHERE type='Topic' ORDER BY cnt DESC LIMIT ?",
        (limit,),
    )
    rows = c.fetchall()
    conn.close()
    return rows


def format_results(results):
    if not results:
        return "No results found."

    lines = [f"Found {len(results)} result(s):\n"]
    for r in results:
        lines.append(f"### [{r['type']}] {r['label']}")
        if r["source_url"]:
            lines.append(f"  url: {r['source_url']}")
        lines.append(f"  id: {r['id']}")

        props = r["properties"]
        for k, v in props.items():
            if k in SKIP or v is None or v == "" or v == []:
                continue
            vs = json.dumps(v)[:400] if isinstance(v, (list, dict)) else str(v)[:400]
            lines.append(f"  {k}: {vs}")

        for k in EXCERPT_KEYS:
            val = props.get(k, "")
            if val:
                lines.append(f"  {k} (excerpt): {str(val)[:700]}…")
                break

        if r["neighbors"]:
            lines.append(f"  connections ({len(r['neighbors'])}):")
            for nb in r["neighbors"][:12]:
                arrow = "→" if nb["direction"] == "out" else "←"
                lines.append(f"    {arrow} {nb['relationship']}  [{nb['type']}] {nb['label'][:70]}")
            if len(r["neighbors"]) > 12:
                lines.append(f"    … +{len(r['neighbors'])-12} more")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Query the media knowledge graph")
    parser.add_argument("db_path", help="Path to graph.db")
    parser.add_argument("search", nargs="?", default="", help="FTS5 search term")
    parser.add_argument(
        "--type", "-t", dest="node_type",
        help="Node type filter: Video|Webpage|Transcript|TranscriptChunk|Chapter|Frame|Section|Topic|Insight|Claim|Decision|Risk|Recommendation|Playlist|BookmarkFolder",
    )
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--topics", action="store_true", help="Show top topics in the graph")
    args = parser.parse_args()

    db = Path(args.db_path)
    if not db.exists():
        print(f"ERROR: Not found: {db}")
        sys.exit(1)

    if args.summary:
        s = summarise(db)
        if args.json:
            print(json.dumps(s, indent=2))
        else:
            print(f"Nodes: {s['total_nodes']}  Edges: {s['total_edges']}\n")
            print("Node types:")
            for t, n in s["node_types"].items():
                print(f"  {t:<20} {n}")
            print("\nEdge types:")
            for t, n in s["top_edge_types"].items():
                print(f"  {t:<30} {n}")
            if s["recent_videos"]:
                print("\nRecent videos:")
                for v in s["recent_videos"]:
                    print(f"  [{v['channel']}] {v['title'][:70]}")
        return

    if args.topics:
        rows = top_topics(db, args.limit or 30)
        if args.json:
            print(json.dumps([{"topic": r[0], "mentions": r[1]} for r in rows], indent=2))
        else:
            print(f"Top {len(rows)} topics:\n")
            for term, cnt in rows:
                print(f"  {cnt:>4}  {term}")
        return

    results = query_graph(db, args.search, args.node_type, args.depth, args.limit)
    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        print(format_results(results))


if __name__ == "__main__":
    main()
