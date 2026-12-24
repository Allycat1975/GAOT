"""Governed creative-memory layer for the Genesis Media Knowledge Graph."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[3]
GRAPH_DB = WORKSPACE / "_warehouse/knowledge/creative_director/_media_graph_output/graph.db"
GOVERNANCE_DIR = WORKSPACE / "_warehouse/knowledge/creative_director/media_graph_governance"
SEARCH_ROOTS = (
    WORKSPACE / "_warehouse/knowledge/techniques",
    WORKSPACE / "_warehouse/knowledge/creative",
    WORKSPACE / "_warehouse/knowledge/creative_director/synthesis",
    WORKSPACE / "forest_launch",
    WORKSPACE / "genie/brand",
)


def stable_id(kind: str, key: str) -> str:
    return hashlib.sha256(f"creative-memory::{kind}::{key}".encode("utf-8")).hexdigest()[:16]


CURATED_NODES = [
    {
        "key": "technique-warm-internal-light",
        "type": "Technique",
        "label": "Warm Internal Light With Quiet Authority",
        "source_url": "",
        "properties": {
            "summary": "Warm diffuse light is held inside believable material and reaches the surface as a broad, restrained shimmer. It must not become veins, circuitry, glowing seams or glitter.",
            "aliases": ["shimmer", "inner light", "internal light", "lit from within", "warm glow", "living light"],
            "projects": ["FOREST", "GENIE"],
            "status": "active",
            "strength": 10,
            "technique_file": "_warehouse/knowledge/techniques/warm-internal-light-quiet-authority.md",
            "positive_transfer": ["volumetric warmth", "light through material", "quiet dark areas", "pearlescent cloth response"],
            "avoid": ["digital veins", "neural pathways", "circuitry", "branching light lines", "glowing seams", "glitter"],
        },
    },
    {
        "key": "reference-forest-internal-light",
        "type": "ReferenceAsset",
        "label": "FOREST - Internally Lit Living World",
        "source_url": "",
        "properties": {
            "summary": "Positive evidence for warm internal light, dark material containing illumination, and concentrated wonder.",
            "path": "forest_launch/media_raw/US FOREST/v4-fal-renders/establishing_final_v2.png",
            "project": "FOREST",
            "evidence_role": "positive-lighting-reference",
            "transfer_limits": ["Do not transfer root-line geometry to GENIE clothing", "Do not reproduce particles at the expense of the face"],
        },
    },
    {
        "key": "reference-forest-circuitry-negative",
        "type": "Risk",
        "label": "FOREST Algorithm Beat - Digital Vein Negative Control",
        "source_url": "",
        "properties": {
            "summary": "The routed luminous lines work as FOREST infrastructure but become digital veins or circuitry when transferred to a human character.",
            "path": "forest_launch/media_raw/US FOREST/v4-fal-renders/theforest_algorithm_beat.png",
            "project": "GENIE",
            "risk": "literal network geometry overwhelms warmth and human authority",
            "status": "active-avoid",
        },
    },
    {
        "key": "reference-genie-presence-desktop",
        "type": "ReferenceAsset",
        "label": "GENIE Presence Desktop - Approved Constant Advisor Reference",
        "source_url": "",
        "properties": {
            "summary": "Guardian-approved as brilliant, simple and effective. This fixes the female Advisor character, warm restrained palette, direct wish invitation and quiet authority.",
            "path": "genie/brand/GENIE_PRESENCE_DESKTOP.png",
            "project": "GENIE",
            "approval": "brilliant, simple and effective",
            "status": "approved-reference",
        },
    },
    {
        "key": "decision-genie-character-lock",
        "type": "Decision",
        "label": "GENIE Constant Advisor Character Lock",
        "source_url": "",
        "properties": {
            "summary": "Keep the female Constant Advisor character from GENIE_PRESENCE_DESKTOP.png. Do not replace her with newly generated faces. Refine effects around the locked character.",
            "authority": "CEO / Guardian",
            "date": "2026-08-13",
            "project": "GENIE",
            "status": "active",
        },
    },
    {
        "key": "recommendation-creative-prior-art-preflight",
        "type": "Recommendation",
        "label": "Creative Prior-Art Preflight Is Mandatory",
        "source_url": "",
        "properties": {
            "summary": "Before proposing or generating a creative treatment, search transcripts, techniques, approved assets, project decisions and negative controls for prior Genesis work.",
            "command": "python _warehouse/skills/media-knowledge-graph/creative_memory.py preflight \"<effect or method>\"",
            "status": "required",
            "owner": "Creative Director / Media Knowledge Graph",
        },
    },
]

CURATED_EDGES = [
    ("technique-warm-internal-light", "reference-forest-internal-light", "EVIDENCED_BY"),
    ("technique-warm-internal-light", "reference-forest-circuitry-negative", "GUARDED_BY"),
    ("technique-warm-internal-light", "reference-genie-presence-desktop", "APPLIES_TO"),
    ("decision-genie-character-lock", "reference-genie-presence-desktop", "LOCKS_REFERENCE"),
    ("recommendation-creative-prior-art-preflight", "technique-warm-internal-light", "SURFACES"),
]


def connect(db_path: Path = GRAPH_DB) -> sqlite3.Connection:
    if not db_path.exists():
        raise SystemExit(f"Graph not found: {db_path}")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def seed(db_path: Path = GRAPH_DB) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with connect(db_path) as conn:
        for node in CURATED_NODES:
            node_id = stable_id(node["type"], node["key"])
            props = json.dumps(node["properties"], ensure_ascii=True)
            conn.execute(
                "INSERT OR REPLACE INTO nodes(id,type,label,properties,source_url,created_at) VALUES(?,?,?,?,?,?)",
                (node_id, node["type"], node["label"], props, node["source_url"], now),
            )
            conn.execute("DELETE FROM nodes_fts WHERE id=?", (node_id,))
            conn.execute(
                "INSERT INTO nodes_fts(id,label,type,properties,source_url) VALUES(?,?,?,?,?)",
                (node_id, node["label"], node["type"], props, node["source_url"]),
            )

        by_key = {node["key"]: stable_id(node["type"], node["key"]) for node in CURATED_NODES}
        for source_key, target_key, edge_type in CURATED_EDGES:
            source_id = by_key[source_key]
            target_id = by_key[target_key]
            edge_id = stable_id("edge", f"{source_id}:{edge_type}:{target_id}")
            conn.execute(
                "INSERT OR REPLACE INTO edges(id,source_id,target_id,type,properties) VALUES(?,?,?,?,?)",
                (edge_id, source_id, target_id, edge_type, "{}"),
            )
    print(f"Seeded {len(CURATED_NODES)} creative-memory nodes and {len(CURATED_EDGES)} edges into {db_path}")


def tokens(query: str) -> list[str]:
    ignored = {"and", "for", "from", "into", "the", "with", "this", "that", "genie", "clothing"}
    return [token for token in re.findall(r"[a-z0-9-]{3,}", query.lower()) if token not in ignored]


def graph_search(conn: sqlite3.Connection, query: str, limit: int) -> list[sqlite3.Row]:
    terms = tokens(query)
    if not terms:
        return []
    expression = " OR ".join(f"{term}*" for term in terms[:10])
    return conn.execute(
        "SELECT id,label,type,properties,source_url,bm25(nodes_fts) AS rank FROM nodes_fts WHERE nodes_fts MATCH ? LIMIT ?",
        (expression, max(limit * 4, limit)),
    ).fetchall()


def file_search(query: str, limit: int) -> list[dict]:
    terms = tokens(query)
    results = []
    extensions = {".md", ".txt", ".html", ".json"}
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in extensions or path.stat().st_size > 2_000_000:
                continue
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lowered = content.lower()
            score = sum(lowered.count(term) for term in terms)
            if not score:
                continue
            first = min((lowered.find(term) for term in terms if term in lowered), default=0)
            start = max(0, first - 100)
            excerpt = re.sub(r"\s+", " ", content[start:first + 420]).strip()
            results.append({"path": path.relative_to(WORKSPACE).as_posix(), "score": score, "excerpt": excerpt})
    return sorted(results, key=lambda item: (-item["score"], item["path"]))[:limit]


def preflight(query: str, limit: int, db_path: Path = GRAPH_DB) -> None:
    seed(db_path)
    with connect(db_path) as conn:
        rows = graph_search(conn, query, limit)
    type_weight = {"Decision": 8, "Recommendation": 7, "Technique": 7, "Risk": 6, "ReferenceAsset": 6, "Insight": 5, "TranscriptChunk": 4}
    ranked = sorted(rows, key=lambda row: (-type_weight.get(row["type"], 0), row["rank"]))[:limit]

    print(f"\nCREATIVE PRIOR-ART PREFLIGHT: {query}\n")
    print("GRAPH EVIDENCE")
    if not ranked:
        print("  No graph evidence found.")
    for row in ranked:
        props = json.loads(row["properties"] or "{}")
        excerpt = props.get("summary") or props.get("text") or props.get("description") or ""
        print(f"  [{row['type']}] {row['label']}")
        if excerpt:
            print(f"    {re.sub(r'\s+', ' ', str(excerpt))[:320]}")
        if props.get("path"):
            print(f"    path: {props['path']}")

    print("\nOWNED PROJECT EVIDENCE")
    local = file_search(query, limit)
    if not local:
        print("  No owned project evidence found.")
    for item in local:
        print(f"  {item['path']} (score {item['score']})")
        print(f"    {item['excerpt'][:320]}")

    print("\nGATE")
    if ranked or local:
        print("  Prior work exists. Record what transfers, what must not transfer, and the evidence path before generating.")
    else:
        print("  No prior work surfaced. Record this result before beginning new exploration.")


def caption_group(path: Path) -> str:
    name = path.name.lower()
    name = re.sub(r"\.(?:en|en-us|en-orig|en-gb|auto|orig)(?:-[a-z0-9]+)?\.(?:vtt|srt)$", "", name)
    name = re.sub(r"\.(?:vtt|srt)$", "", name)
    return name


def audit(db_path: Path = GRAPH_DB) -> None:
    seed(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT properties FROM nodes WHERE type='Video'").fetchall()
    ingested_paths = set()
    ingested_video_ids = set()
    for row in rows:
        props = json.loads(row["properties"] or "{}")
        if props.get("video_id"):
            ingested_video_ids.add(str(props["video_id"]).lower())
        transcript_file = props.get("transcript_file")
        if transcript_file:
            try:
                ingested_paths.add(str(Path(transcript_file).resolve()).lower())
            except OSError:
                pass

    files = []
    excluded = {".git", "node_modules", ".tmp"}
    for pattern in ("*.vtt", "*.srt"):
        for path in WORKSPACE.rglob(pattern):
            if any(part in excluded for part in path.parts):
                continue
            resolved = str(path.resolve()).lower()
            relative = path.relative_to(WORKSPACE).as_posix()
            group = caption_group(path)
            matched_video_id = next((video_id for video_id in ingested_video_ids if video_id in group), None)
            if resolved in ingested_paths:
                status = "ingested"
                match_basis = "exact-path"
            elif matched_video_id:
                status = "ingested"
                match_basis = "video-id"
            elif "/deferred/" in f"/{relative.lower()}":
                status = "deferred"
                match_basis = "explicit-deferred-folder"
            elif relative.startswith("_warehouse/knowledge/creative_director/"):
                status = "related-uningested"
                match_basis = "creative-director-scope"
            elif relative.startswith("_warehouse/knowledge/"):
                status = "other-knowledge"
                match_basis = "knowledge-scope"
            else:
                status = "unclassified"
                match_basis = "none"
            files.append({
                "path": relative,
                "status": status,
                "match_basis": match_basis,
                "group": group,
                "size_bytes": path.stat().st_size,
            })

    counts = {}
    unique_counts = {}
    for item in files:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    for status in counts:
        unique_counts[status] = len({item["group"] for item in files if item["status"] == status})
    unique_groups = len({item["group"] for item in files})
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "canonical_graph": GRAPH_DB.relative_to(WORKSPACE).as_posix(),
        "caption_files": len(files),
        "estimated_unique_source_groups": unique_groups,
        "status_counts": counts,
        "unique_group_counts": unique_counts,
        "files": sorted(files, key=lambda item: (item["status"], item["path"])),
    }

    GOVERNANCE_DIR.mkdir(parents=True, exist_ok=True)
    (GOVERNANCE_DIR / "transcript_coverage.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Creative Media Graph Transcript Coverage",
        "",
        f"Generated: {report['generated_at']}",
        f"Canonical graph: `{report['canonical_graph']}`",
        f"Caption files discovered: **{len(files)}**",
        f"Estimated unique source groups: **{unique_groups}**",
        "",
        "## Status",
        "",
        "| Status | Files | Source groups | Meaning |",
        "|---|---:|---:|---|",
        f"| ingested | {counts.get('ingested', 0)} | {unique_counts.get('ingested', 0)} | Caption matches a Video node by exact path or stable video ID |",
        f"| deferred | {counts.get('deferred', 0)} | {unique_counts.get('deferred', 0)} | Explicitly retained outside the active corpus pending relevance or scope review |",
        f"| related-uningested | {counts.get('related-uningested', 0)} | {unique_counts.get('related-uningested', 0)} | In Creative Director knowledge but not linked by exact path or video ID |",
        f"| other-knowledge | {counts.get('other-knowledge', 0)} | {unique_counts.get('other-knowledge', 0)} | Discoverable elsewhere in Warehouse knowledge; classify before ingesting |",
        f"| unclassified | {counts.get('unclassified', 0)} | {unique_counts.get('unclassified', 0)} | Outside current knowledge collections; review relevance |",
        "",
        "## Governance",
        "",
        "This ledger is federated coverage, not a duplication instruction. Review `related-uningested` first, then classify other collections by project relevance and source identity. Language and format variants remain separate files but share an estimated source group.",
        "",
    ]
    (GOVERNANCE_DIR / "TRANSCRIPT_COVERAGE.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("caption_files", "estimated_unique_source_groups", "status_counts", "unique_group_counts")}, indent=2))
    print(f"Wrote {GOVERNANCE_DIR / 'TRANSCRIPT_COVERAGE.md'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Governed creative memory for the Media Knowledge Graph")
    parser.add_argument("command", choices=("seed", "preflight", "audit"))
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--db", type=Path, default=GRAPH_DB)
    args = parser.parse_args()

    if args.command == "seed":
        seed(args.db)
    elif args.command == "preflight":
        if not args.query.strip():
            parser.error("preflight requires a query")
        preflight(args.query, args.limit, args.db)
    else:
        audit(args.db)


if __name__ == "__main__":
    main()
