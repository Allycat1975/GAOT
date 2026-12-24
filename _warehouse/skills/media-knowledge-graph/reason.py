"""
Media Knowledge Graph — Strategic Reasoner
Usage:
  python reason.py <db_path> <question>
  python reason.py <db_path> <question> --graph-root _warehouse/knowledge
  python reason.py <db_path> <question> --extra-graph other/graph.db

Builds a higher-order synthesis over graph state nodes and supporting transcript/web evidence.
Can also consult additional trusted graphs and stores lightweight run snapshots so surfaced
conclusions can be marked as new, stable, changed, or retired across repeated runs.
"""

import sys
import sqlite3
import json
import argparse
import re
import hashlib
import math
from pathlib import Path
from datetime import datetime

from ingest import load_project_profiles, resolve_project_ids


STATE_TYPES = ("Insight", "Claim", "Decision", "Risk", "Recommendation")
EVIDENCE_TYPES = ("TranscriptChunk", "Chapter", "Section", "Transcript", "Webpage", "Video")
SEARCH_STOP = {
    "a", "an", "and", "are", "at", "be", "by", "do", "does", "for", "from",
    "general", "how", "i", "in", "influence", "is", "it", "its", "magic",
    "of", "on", "or", "should", "the", "their", "them", "they", "this",
    "to", "us", "we", "what", "with", "our", "your", "into", "than", "that",
}

TYPE_WEIGHTS = {
    "Decision": 8,
    "Recommendation": 7,
    "Insight": 6,
    "Risk": 6,
    "Claim": 5,
    "TranscriptChunk": 4,
    "Chapter": 3,
    "Section": 2,
    "Transcript": 1,
    "Webpage": 1,
    "Video": 1,
}

EVIDENCE_TYPE_BONUS = {
    "TranscriptChunk": 4,
    "Chapter": 3,
    "Section": 2,
    "Webpage": 1,
    "Transcript": 0,
    "Video": 0,
}

TRUST_SCORES = {
    "trusted": 3,
    "working": 2,
    "experimental": 1,
    "untrusted": 0,
}

STANCE_RULES = {
    "existing_flow": [
        "existing demand", "integrations", "integration", "distribution", "discovery",
        "discoverability", "marketplace", "buyer", "tiktok", "channel",
    ],
    "standalone_market": [
        "standalone market", "destination", "platform expansion", "broad platform", "own market",
    ],
    "narrow_focus": [
        "narrow", "focused", "focus", "wedge", "constraint", "constraints", "scope",
    ],
    "broad_platform": [
        "broad", "platform", "expansion", "breadth", "all-in-one", "everything app",
    ],
    "privacy_control": [
        "privacy", "user control", "control", "trust", "ownership",
    ],
    "data_extraction": [
        "barter", "give up information", "creepiness", "surveillance", "attention",
    ],
    "trend_chasing": [
        "trend", "trends", "psychology", "marketing", "brand", "viral",
    ],
    "infrastructure_building": [
        "infrastructure", "operating system", "system", "workflow", "compute", "data centers",
        "information economy", "infrastructure shift",
    ],
    "timing_gate": [
        "too early", "timing", "market readiness", "adoption", "counterparties",
    ],
}

OPPOSITE_STANCES = {
    "existing_flow": "standalone_market",
    "standalone_market": "existing_flow",
    "narrow_focus": "broad_platform",
    "broad_platform": "narrow_focus",
    "privacy_control": "data_extraction",
    "data_extraction": "privacy_control",
    "trend_chasing": "infrastructure_building",
    "infrastructure_building": "trend_chasing",
}

DEFAULT_SIGNAL_VARIABLES = {
    "counterparties": ["counterparties", "buyers", "buyer", "partners", "distribution", "adoption"],
    "distribution": ["distribution", "integration", "discoverability", "channel", "marketplace", "buyer"],
    "market_readiness": ["market readiness", "adoption", "timing", "demand", "trend"],
    "timing": ["timing", "too early", "adoption", "trend"],
    "privacy": ["privacy", "trust", "control", "ownership"],
    "user_control": ["control", "ownership", "trust", "privacy"],
    "trust": ["trust", "control", "privacy", "brand"],
    "integration": ["integration", "workflow", "system", "distribution"],
    "discoverability": ["discoverability", "distribution", "channel", "audience"],
    "infrastructure_shift": ["infrastructure", "operating system", "system", "workflow", "compute"],
    "infrastructure_readiness": ["infrastructure", "readiness", "adoption", "timing", "system"],
    "information_value": ["information", "economy", "infrastructure", "system"],
    "historical_precedent": ["precedent", "lineage", "history", "smartphone", "general magic"],
    "market_thesis": ["market thesis", "information economy", "infrastructure", "adoption"],
}

GENERIC_SIGNAL_TERMS = {
    "source", "claims", "claim", "warns", "being", "directionally", "frames",
    "prefer", "prioritize", "product", "thesis", "summary", "using",
}

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY = BASE_DIR / "graph_registry.json"
DEFAULT_SNAPSHOT_DB = BASE_DIR / "reasoning_memory.db"
TEMPORAL_PROP_KEYS = (
    "published_date",
    "published_at",
    "upload_date",
    "timestamp",
    "date",
    "modified_date",
    "updated_at",
)


def stable_hash(parts):
    material = "||".join(str(p) for p in parts if p is not None)
    return hashlib.sha1(material.encode("utf-8", errors="replace")).hexdigest()[:16]


def slugify(text, limit=80):
    bits = re.findall(r"[a-z0-9]+", (text or "").lower())
    return "-".join(bits)[:limit] or "query"


def tokenize_search(text):
    terms = []
    for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9_\-]+", (text or "").lower()):
        if len(token) < 3 or token in SEARCH_STOP:
            continue
        if token not in terms:
            terms.append(token)
    return terms


def build_match_expression(search_term):
    terms = tokenize_search(search_term)
    if not terms:
        cleaned = (search_term or "").strip().strip('"')
        return f'"{cleaned}"' if cleaned else ""
    return " OR ".join(f"{term}*" for term in terms[:12])


def parse_json(text, default):
    try:
        return json.loads(text) if text else default
    except json.JSONDecodeError:
        return default


def parse_datetime_value(value):
    if value in (None, "", 0):
        return None
    if isinstance(value, (int, float)):
        if value > 1000000000:
            try:
                return datetime.fromtimestamp(value)
            except (OverflowError, OSError, ValueError):
                return None
        return None

    text = str(value).strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00") if text.endswith("Z") else text

    try:
        return datetime.fromisoformat(normalized).replace(tzinfo=None)
    except ValueError:
        pass

    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10] if fmt != "%Y%m%d" else text[:8], fmt)
        except ValueError:
            continue
    return None


def reference_datetime_for_node(node):
    explicit_candidates = []
    props = node.get("properties", {})
    for key in TEMPORAL_PROP_KEYS:
        dt = parse_datetime_value(props.get(key))
        if dt:
            explicit_candidates.append(dt)
    if explicit_candidates:
        return max(explicit_candidates)

    created_at = parse_datetime_value(node.get("created_at"))
    return created_at


def source_reference_datetime(nodes):
    explicit_candidates = []
    fallback_candidates = []
    for node in nodes:
        props = node.get("properties", {})
        for key in TEMPORAL_PROP_KEYS:
            dt = parse_datetime_value(props.get(key))
            if dt:
                explicit_candidates.append(dt)
        created_at = parse_datetime_value(node.get("created_at"))
        if created_at:
            fallback_candidates.append(created_at)
    if explicit_candidates:
        return max(explicit_candidates)
    if fallback_candidates:
        return max(fallback_candidates)
    return None


def build_decay_metrics(state, now=None):
    now = now or datetime.now()
    source_dt = parse_datetime_value(state.get("source_reference_at"))
    if source_dt:
        freshest = source_dt
    else:
        candidates = []
        state_dt = reference_datetime_for_node(state)
        if state_dt:
            candidates.append(state_dt)

        for evidence in state.get("evidence", []):
            dt = parse_datetime_value(evidence.get("reference_at")) or parse_datetime_value(evidence.get("created_at"))
            if dt:
                candidates.append(dt)
        freshest = max(candidates) if candidates else None
    age_days = None
    if freshest:
        age_days = max(0.0, (now - freshest).total_seconds() / 86400.0)
        freshness = 1.0 / (1.0 + (age_days / 45.0))
    else:
        freshness = 0.65

    support_count = max(state.get("support_count", 1), 1)
    reinforcement = min(0.12 * max(support_count - 1, 0), 0.48)
    decay_score = min(1.35, freshness + reinforcement)

    status = "unknown"
    if age_days is not None:
        if age_days <= 14:
            status = "current"
        elif age_days <= 60:
            status = "recent"
        elif age_days <= 180:
            status = "aging"
        else:
            status = "stale"

    return {
        "reference_at": freshest.isoformat() if freshest else "",
        "age_days": round(age_days, 1) if age_days is not None else None,
        "freshness_status": status,
        "freshness_score": round(freshness, 3),
        "reinforcement_score": round(reinforcement, 3),
        "decay_score": round(decay_score, 3),
    }


def state_project_ids(state):
    props = state.get("properties", {})
    project_ids = []
    primary = props.get("project_primary", "")
    if primary:
        project_ids.append(primary)
    for project_id in props.get("project_tags", []):
        if project_id and project_id not in project_ids:
            project_ids.append(project_id)
    return project_ids


def project_detail_for_state(state, project_id):
    for detail in state.get("properties", {}).get("project_tag_details", []):
        if detail.get("project_id") == project_id:
            return detail
    return None


def strong_project_ids(state):
    ids = []
    for detail in state.get("properties", {}).get("project_tag_details", []):
        if detail.get("match_strength") in ("primary", "strong_secondary"):
            project_id = detail.get("project_id")
            if project_id and project_id not in ids:
                ids.append(project_id)
    return ids


def project_match_score(state, project_ids):
    if not project_ids:
        return 0
    props = state.get("properties", {})
    matched = set(strong_project_ids(state)) & set(project_ids)
    if not matched:
        return 0
    score = len(matched) * 3
    if props.get("project_primary") in matched:
        score += 4
    score += min(props.get("project_relevance_score", 0), 4)
    return score


def project_label(project_id, project_profiles):
    return project_profiles.get(project_id, {}).get("label", project_id)


def resolve_project_targets(project_text, project_profiles):
    targets = []
    seen = set()
    for project_id in resolve_project_ids(project_text, project_profiles):
        if project_id in seen:
            continue
        seen.add(project_id)
        profile = dict(project_profiles.get(project_id, {}))
        profile.setdefault("id", project_id)
        profile.setdefault("label", project_label(project_id, project_profiles))
        profile.setdefault("strategic_variables", [])
        targets.append(profile)
    return targets


def state_project_labels(state, project_profiles):
    props = state.get("properties", {})
    labels = []
    for detail in props.get("project_tag_details", []):
        label = detail.get("project_label")
        if label and label not in labels:
            labels.append(label)
    for project_id in state_project_ids(state):
        label = project_label(project_id, project_profiles)
        if label and label not in labels:
            labels.append(label)
    return labels


def transfer_overlap_variables(state, target_profile):
    strategic_variables = set(target_profile.get("strategic_variables", []))
    if not strategic_variables:
        return []
    overlap = []
    for variable in state.get("properties", {}).get("state_variables", []):
        if variable in strategic_variables and variable not in overlap:
            overlap.append(variable)
    return overlap


def transfer_relation(state, target_project_id, overlap_variables):
    source_ids = state_project_ids(state)
    strong_ids = strong_project_ids(state)
    detail = project_detail_for_state(state, target_project_id)
    if target_project_id in strong_ids:
        return "direct"
    if detail and detail.get("score", 0) > 0:
        return "weak-secondary"
    if "holding_strategy" in source_ids and overlap_variables:
        return "holding-transfer"
    if overlap_variables:
        return "adjacent-transfer"
    return ""


def project_transfer_score(state, target_project_id, target_profile):
    source_ids = state_project_ids(state)
    strong_ids = strong_project_ids(state)
    detail = project_detail_for_state(state, target_project_id)
    overlap_variables = transfer_overlap_variables(state, target_profile)
    if target_project_id not in source_ids and not overlap_variables:
        return 0

    score = len(overlap_variables) * 4
    if target_project_id in strong_ids:
        score += 6
    elif detail:
        score += 2
    if state.get("properties", {}).get("project_primary") == target_project_id:
        score += 4
    if target_project_id != "holding_strategy" and "holding_strategy" in source_ids:
        score += 3
    if any(project_id not in ("", target_project_id) for project_id in strong_ids):
        score += 1
    score += min(state.get("support_count", 1), 3)
    score += int(round(state.get("decay_score", 0.65) * 3))
    score += TRUST_SCORES.get(state.get("graph_trust", ""), 0)
    if state["type"] == "Decision":
        score += 3
    elif state["type"] == "Recommendation":
        score += 2
    elif state["type"] in ("Risk", "Insight"):
        score += 1
    return score


def load_registry(registry_path):
    path = Path(registry_path)
    if not path.exists():
        return {"graphs": []}
    return parse_json(path.read_text(encoding="utf-8", errors="replace"), {"graphs": []})


def heuristic_trust(path):
    text = str(path).lower()
    if "_smoke_" in text:
        return "untrusted"
    if "\\knowledge\\" in text or "/knowledge/" in text:
        return "working"
    if "\\tools\\" in text or "/tools/" in text:
        return "experimental"
    return "working"


def graph_label_from_path(path):
    generic = {"graph", "04_graph", "_media_graph_output", "_work"}
    parts = [part for part in Path(path).parts[:-1] if part.lower() not in generic]
    for part in reversed(parts):
        cleaned = part.strip().strip("_")
        if cleaned:
            return cleaned.replace("_", " ").title()
    return Path(path).stem


def merge_graph_entry(path, registry_index, include_untrusted):
    resolved = Path(path).resolve()
    reg = registry_index.get(str(resolved))
    trust = reg.get("trust") if reg else heuristic_trust(resolved)
    enabled = reg.get("enabled", True) if reg else True
    if trust == "untrusted" and not include_untrusted:
        return None
    if not enabled and not reg.get("force_include", False):
        return None
    return {
        "graph_id": stable_hash([str(resolved)]),
        "path": resolved,
        "label": reg.get("label") if reg else graph_label_from_path(resolved),
        "trust": trust,
        "trust_score": TRUST_SCORES.get(trust, 0),
        "tags": reg.get("tags", []) if reg else [],
    }


def discover_graphs(primary_db, extra_graphs, graph_roots, registry_path, include_untrusted):
    registry = load_registry(registry_path)
    registry_index = {}
    for item in registry.get("graphs", []):
        reg_path = Path(item["path"])
        if not reg_path.is_absolute():
            reg_path = Path.cwd() / reg_path
        registry_index[str(reg_path.resolve())] = item

    candidate_paths = [Path(primary_db)]
    candidate_paths.extend(Path(p) for p in extra_graphs)
    for root in graph_roots:
        candidate_paths.extend(Path(root).rglob("graph.db"))
    for item in registry.get("graphs", []):
        reg_path = Path(item["path"])
        if not reg_path.is_absolute():
            reg_path = Path.cwd() / reg_path
        candidate_paths.append(reg_path)

    seen = set()
    graphs = []
    for path in candidate_paths:
        if not path.exists():
            continue
        resolved = path.resolve()
        if str(resolved) in seen:
            continue
        seen.add(str(resolved))
        merged = merge_graph_entry(resolved, registry_index, include_untrusted)
        if merged:
            graphs.append(merged)

    graphs.sort(key=lambda item: (-item["trust_score"], item["label"], str(item["path"])))
    return graphs


def row_to_node(row, graph):
    return {
        "id": row[0],
        "label": row[1],
        "type": row[2],
        "properties": parse_json(row[3], {}),
        "source_url": row[4],
        "rank": row[5] if len(row) > 5 else 0,
        "created_at": row[6] if len(row) > 6 else "",
        "graph_id": graph["graph_id"],
        "graph_label": graph["label"],
        "graph_path": str(graph["path"]),
        "graph_trust": graph["trust"],
        "graph_tags": graph.get("tags", []),
    }


def ensure_reasoning_tables(conn):
    c = conn.cursor()
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS reasoning_runs (
            run_id TEXT PRIMARY KEY,
            query_key TEXT NOT NULL,
            question TEXT NOT NULL,
            project TEXT,
            created_at TEXT NOT NULL,
            synthesis_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reasoning_state_snapshots (
            run_id TEXT NOT NULL,
            query_key TEXT NOT NULL,
            state_key TEXT NOT NULL,
            state_signature TEXT NOT NULL,
            created_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            PRIMARY KEY (run_id, state_key)
        );
        CREATE INDEX IF NOT EXISTS idx_reasoning_runs_query_key
            ON reasoning_runs(query_key, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_reasoning_snapshots_query_key
            ON reasoning_state_snapshots(query_key, created_at DESC);
        """
    )
    conn.commit()


def node_source_column(conn):
    """legacy-data-graph's schema uses 'source_file'; media-knowledge-graph uses 'source_url'.
    Cross-graph queries via the registry (--registry/--extra-graph/--graph-root) hit both
    schemas on the same connection pool, so detect which column this graph actually has
    instead of hardcoding one. Fixed 2026-08-15 — this broke every cross-graph reasoning call
    the first time a legacy-data-graph output was registered alongside a media-graph output."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(nodes)").fetchall()}
    if "source_url" in cols:
        return "source_url"
    if "source_file" in cols:
        return "source_file"
    return None  # neither present — caller substitutes a NULL literal


def fetch_candidates_from_conn(conn, graph, search_term, types, limit):
    c = conn.cursor()
    placeholders = ",".join("?" for _ in types)
    src_col = node_source_column(conn)
    src_expr = src_col if src_col else "NULL"
    if search_term:
        match_expr = build_match_expression(search_term)
        try:
            c.execute(
                f"SELECT id,label,type,properties,{src_expr},bm25(nodes_fts),created_at "
                f"FROM nodes_fts WHERE nodes_fts MATCH ? AND type IN ({placeholders}) LIMIT ?",
                (match_expr, *types, limit),
            )
            rows = c.fetchall()
        except sqlite3.OperationalError:
            pat = f"%{search_term}%"
            c.execute(
                f"SELECT id,label,type,properties,{src_expr},0,created_at "
                f"FROM nodes WHERE (label LIKE ? OR properties LIKE ?) AND type IN ({placeholders}) LIMIT ?",
                (pat, pat, *types, limit),
            )
            rows = c.fetchall()
    else:
        c.execute(
            f"SELECT id,label,type,properties,{src_expr},0,created_at FROM nodes WHERE type IN ({placeholders}) LIMIT ?",
            (*types, limit),
        )
        rows = c.fetchall()
    nodes = [row_to_node(row, graph) for row in rows]
    nodes.sort(
        key=lambda node: (
            -TYPE_WEIGHTS.get(node["type"], 0),
            node["rank"],
            -TRUST_SCORES.get(node["graph_trust"], 0),
            node["label"],
        )
    )
    return nodes


def fetch_linked_states_from_conn(conn, graph, evidence_nodes):
    if not evidence_nodes:
        return []
    transcript_ids = []
    c = conn.cursor()
    for node in evidence_nodes:
        if node["type"] == "Transcript":
            transcript_ids.append(node["id"])
            continue
        c.execute(
            "SELECT source_id FROM edges WHERE target_id=? AND type='HAS_CHUNK' "
            "UNION SELECT source_id FROM edges WHERE target_id=? AND type='HAS_SECTION'",
            (node["id"], node["id"]),
        )
        transcript_ids.extend(row[0] for row in c.fetchall())
    transcript_ids = sorted(set(transcript_ids))
    if not transcript_ids:
        return []
    placeholders = ",".join("?" for _ in transcript_ids)
    src_col = node_source_column(conn)
    src_select = f"n.{src_col}" if src_col else "NULL"
    c.execute(
        f"SELECT n.id,n.label,n.type,n.properties,{src_select},0,n.created_at "
        f"FROM edges e JOIN nodes n ON n.id=e.target_id "
        f"WHERE e.type='HAS_STATE' AND e.source_id IN ({placeholders})",
        transcript_ids,
    )
    return [row_to_node(row, graph) for row in c.fetchall()]


def fetch_project_tagged_states_from_conn(conn, graph, project_ids, limit):
    if not project_ids:
        return []
    c = conn.cursor()
    placeholders = ",".join("?" for _ in STATE_TYPES)
    project_checks = " OR ".join("properties LIKE ?" for _ in project_ids)
    params = [*STATE_TYPES, *[f"%{project_id}%" for project_id in project_ids], limit]
    src_expr = node_source_column(conn) or "NULL"
    c.execute(
        f"SELECT id,label,type,properties,{src_expr},0,created_at FROM nodes "
        f"WHERE type IN ({placeholders}) AND ({project_checks}) LIMIT ?",
        params,
    )
    return [row_to_node(row, graph) for row in c.fetchall()]


def fetch_supporting_nodes_from_conn(conn, graph, source_url, limit=20):
    c = conn.cursor()
    src_col = node_source_column(conn)
    if not src_col:
        return []
    c.execute(
        f"SELECT id,label,type,properties,{src_col},0,created_at FROM nodes "
        f"WHERE {src_col}=? AND type IN ('TranscriptChunk','Chapter','Section','Transcript','Webpage','Video') "
        f"LIMIT ?",
        (source_url, limit),
    )
    return [row_to_node(row, graph) for row in c.fetchall()]


def normalize_terms(values):
    terms = []
    for value in values:
        if isinstance(value, str):
            pieces = re.findall(r"[A-Za-z0-9][A-Za-z0-9_\-]+", value.lower().replace("_", " "))
        else:
            pieces = re.findall(r"[A-Za-z0-9][A-Za-z0-9_\-]+", str(value).lower())
        for piece in pieces:
            if len(piece) < 3 or piece in SEARCH_STOP:
                continue
            if piece not in terms:
                terms.append(piece)
    return terms


def state_terms(state, question_terms):
    props = state["properties"]
    triggers = props.get("state_triggers", [])
    variables = props.get("state_variables", [])
    return normalize_terms(question_terms + [state["label"], props.get("summary", "")] + triggers + variables)


def evidence_text(node):
    props = node["properties"]
    for key in ("text", "summary", "body_text", "description", "full_text"):
        value = props.get(key)
        if value:
            return str(value)
    return ""


def score_evidence_for_state(state, node, question_terms):
    haystack = f"{node['label']} {evidence_text(node)}".lower()
    terms = state_terms(state, question_terms)
    score = 0
    for term in terms:
        if term in haystack:
            score += 2 if term in question_terms else 1
    score += EVIDENCE_TYPE_BONUS.get(node["type"], 0)
    score += TRUST_SCORES.get(node["graph_trust"], 0)
    return score


def select_supporting_evidence(conn, graph, state, question_terms, limit=3):
    related = fetch_supporting_nodes_from_conn(conn, graph, state["source_url"], limit=64)
    scored = []
    for node in related:
        score = score_evidence_for_state(state, node, question_terms)
        if score > 0:
            scored.append((score, node))
    scored.sort(key=lambda item: (-item[0], item[1]["label"]))
    selected = []
    seen = set()
    for score, node in scored:
        if node["id"] in seen:
            continue
        seen.add(node["id"])
        props = node["properties"]
        selected.append({
            "id": node["id"],
            "type": node["type"],
            "label": node["label"],
            "score": score,
            "graph_label": node["graph_label"],
            "graph_path": node["graph_path"],
            "start_formatted": props.get("start_formatted", ""),
            "end_formatted": props.get("end_formatted", ""),
            "created_at": node.get("created_at", ""),
            "reference_at": reference_datetime_for_node(node).isoformat() if reference_datetime_for_node(node) else "",
            "excerpt": evidence_text(node)[:420],
        })
        if len(selected) >= limit:
            break
    return selected


def dedupe_states(states):
    deduped = {}
    for state in states:
        key = (state["graph_id"], state["properties"].get("state_key") or state["id"])
        current = deduped.get(key)
        if not current or current["rank"] > state["rank"]:
            deduped[key] = state
    return list(deduped.values())


def collapse_equivalent_states(states):
    grouped = {}
    for state in states:
        key = (
            state["type"],
            state["label"],
            state["properties"].get("summary", ""),
        )
        grouped.setdefault(key, []).append(state)

    collapsed = []
    for _, items in grouped.items():
        items.sort(
            key=lambda state: (
                -TRUST_SCORES.get(state["graph_trust"], 0),
                0 if state.get("evidence") else 1,
                state["rank"],
                state["label"],
            )
        )
        base = dict(items[0])
        merged_evidence = []
        seen_evidence = set()
        merged_projects = {}
        primary_counts = {}
        for item in items:
            for evidence in item.get("evidence", []):
                evidence_key = (evidence["graph_label"], evidence["type"], evidence["label"])
                if evidence_key in seen_evidence:
                    continue
                seen_evidence.add(evidence_key)
                merged_evidence.append(evidence)
            for detail in item.get("properties", {}).get("project_tag_details", []):
                project_id = detail.get("project_id")
                if not project_id:
                    continue
                current = merged_projects.get(project_id)
                if not current or current.get("score", 0) < detail.get("score", 0):
                    merged_projects[project_id] = dict(detail)
            primary = item.get("properties", {}).get("project_primary", "")
            if primary:
                primary_counts[primary] = primary_counts.get(primary, 0) + 1
        merged_evidence.sort(key=lambda evidence: (-evidence.get("score", 0), evidence["graph_label"], evidence["label"]))
        base["evidence"] = merged_evidence[:3]
        base["support_count"] = len(items)
        base["supporting_graphs"] = sorted({item["graph_label"] for item in items})
        base["supporting_source_labels"] = sorted({
            item["properties"].get("source_label", "")
            for item in items
            if item["properties"].get("source_label")
        })
        if merged_projects:
            ordered_projects = sorted(merged_projects.values(), key=lambda item: (-item.get("score", 0), item["project_label"]))
            base["properties"]["project_tag_details"] = ordered_projects
            base["properties"]["project_tags"] = [item["project_id"] for item in ordered_projects]
            base["properties"]["project_tag_labels"] = [item["project_label"] for item in ordered_projects]
            base["properties"]["project_relevance_score"] = ordered_projects[0].get("score", 0)
        if primary_counts:
            primary = sorted(primary_counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
            base["properties"]["project_primary"] = primary
            if merged_projects.get(primary):
                base["properties"]["project_primary_label"] = merged_projects[primary].get("project_label", primary)
        base["state_snapshot_key"] = stable_hash([
            base["type"],
            base["label"],
            base["properties"].get("summary", ""),
            *base["supporting_graphs"],
            base["support_count"],
        ])
        collapsed.append(base)
    return collapsed


def state_signature(state):
    props = state["properties"]
    evidence_ids = [item["id"] for item in state.get("evidence", [])]
    return stable_hash([
        state["graph_path"],
        state["type"],
        state["label"],
        props.get("summary", ""),
        props.get("state_inputs_hash", ""),
        props.get("state_variables", []),
        evidence_ids,
    ])


def classify_state_change(previous_signature, current_signature):
    if not previous_signature:
        return "new"
    if previous_signature == current_signature:
        return "stable"
    return "changed"


def compare_with_previous(snapshot_conn, query_key, states):
    c = snapshot_conn.cursor()
    c.execute(
        "SELECT state_key,state_signature,payload_json FROM reasoning_state_snapshots "
        "WHERE query_key=? ORDER BY created_at DESC",
        (query_key,),
    )
    previous_by_state = {}
    for state_key, signature, payload_json in c.fetchall():
        if state_key not in previous_by_state:
            previous_by_state[state_key] = {
                "signature": signature,
                "payload": parse_json(payload_json, {}),
            }

    current_keys = set()
    for state in states:
        key = state["state_snapshot_key"]
        current_keys.add(key)
        previous = previous_by_state.get(key, {})
        current_signature = state_signature(state)
        state["state_change"] = classify_state_change(previous.get("signature"), current_signature)
        state["state_signature"] = current_signature

    retired = []
    for state_key, previous in previous_by_state.items():
        if state_key not in current_keys:
            payload = previous.get("payload", {})
            retired.append({
                "state_key": state_key,
                "label": payload.get("label", state_key),
                "type": payload.get("type", "Unknown"),
                "graph_label": payload.get("graph_label", ""),
                "last_state_change": "retired",
            })
    return retired


def build_variable_map(states):
    variable_map = {}
    for state in states:
        for variable in state["properties"].get("state_variables", []):
            variable_map.setdefault(variable, []).append(state)
    return variable_map


def format_variable(variable):
    return variable.replace("_", " ")


def classify_stances(text):
    lower = (text or "").lower()
    stances = set()
    for stance, markers in STANCE_RULES.items():
        if any(marker in lower for marker in markers):
            stances.add(stance)
    return stances


def build_nuanced_conclusions(states, question_terms, cross_graph_signals, tensions):
    conclusions = []
    kinds = {state["type"] for state in states}
    variable_map = build_variable_map(states)

    if "Claim" in kinds and "Risk" in kinds:
        conclusions.append(
            "A strong thesis is present, but the graph is warning that correctness alone is not enough; timing and market readiness decide whether the thesis compounds or stalls."
        )
    if "Decision" in kinds and "Recommendation" in kinds:
        conclusions.append(
            "The graph is pointing toward sequencing rather than scale: earn the right to broaden by first shipping a narrow wedge inside an existing demand network."
        )
    if "Insight" in kinds and "Recommendation" in kinds:
        conclusions.append(
            "This looks more like infrastructure strategy than feature strategy, so positioning, distribution, and ecosystem fit matter at least as much as the product concept itself."
        )

    for variable, related_states in sorted(variable_map.items(), key=lambda item: (-len(item[1]), item[0])):
        kinds_here = {state["type"] for state in related_states}
        if {"Recommendation", "Risk"} <= kinds_here:
            conclusions.append(
                f"`{format_variable(variable)}` is both a lever and a hazard, which means it should be treated as a gated operating variable rather than a background assumption."
            )
        elif {"Decision", "Recommendation"} <= kinds_here:
            conclusions.append(
                f"`{format_variable(variable)}` is emerging as a sequencing variable: decisions around it should be made early because they shape which recommendations are actually executable."
            )

    privacy_states = [state for state in states if "privacy" in state_terms(state, question_terms)]
    if privacy_states:
        conclusions.append(
            "Privacy is surfacing here as a strategic wedge, not merely a compliance issue, which suggests trust and user control can be used to sharpen differentiation."
        )

    distribution_states = [state for state in states if any(
        token in state_terms(state, question_terms) for token in ("distribution", "integration", "discoverability", "network")
    )]
    if distribution_states:
        conclusions.append(
            "Distribution appears to be a first-order variable, so the graph is leaning toward embedding into existing flows before trying to create a standalone behavior."
        )

    corroborated = [item for item in cross_graph_signals if item["graph_count"] >= 2]
    if corroborated:
        top = corroborated[0]
        conclusions.append(
            f"Cross-graph corroboration is building around `{format_variable(top['variable'])}`, which suggests this is not just a single-source intuition but a recurring operating pattern."
        )

    if tensions:
        top = tensions[0]
        conclusions.append(
            f"There is a live tension around `{format_variable(top['variable'])}`: the graph set is not simply agreeing, it is warning that we need sequencing and guardrails rather than one-dimensional conviction."
        )

    unique = []
    for conclusion in conclusions:
        if conclusion not in unique:
            unique.append(conclusion)
    return unique[:10]


def build_action_map(states, cross_graph_signals):
    now = []
    later = []
    risks = []
    for state in states:
        summary = state["properties"].get("summary", "")
        if state["type"] == "Decision":
            now.append(summary)
        elif state["type"] == "Recommendation":
            now.append(summary)
        elif state["type"] == "Risk":
            risks.append(summary)
        elif state["type"] in ("Insight", "Claim"):
            later.append(summary)

    for signal in cross_graph_signals[:3]:
        if signal["graph_count"] >= 2:
            later.append(
                f"Compare how `{format_variable(signal['variable'])}` is showing up across {signal['graph_count']} trusted graphs before locking the next roadmap expansion."
            )

    return {
        "now": dedupe_text(now)[:6],
        "later": dedupe_text(later)[:6],
        "risks": dedupe_text(risks)[:6],
    }


def dedupe_text(items):
    seen = []
    for item in items:
        text = (item or "").strip()
        if text and text not in seen:
            seen.append(text)
    return seen


def build_watchlist(states, cross_graph_signals):
    variable_counts = {}
    for state in states:
        for variable in state["properties"].get("state_variables", []):
            variable_counts[variable] = variable_counts.get(variable, 0) + state.get("support_count", 1)
    for signal in cross_graph_signals:
        variable_counts[signal["variable"]] = max(variable_counts.get(signal["variable"], 0), signal["graph_count"])
    watchlist = []
    variable_map = build_variable_map(states)
    for variable, count in sorted(variable_counts.items(), key=lambda item: (-item[1], item[0])):
        related_kinds = sorted({state["type"] for state in variable_map.get(variable, [])})
        watchlist.append({
            "variable": variable,
            "label": format_variable(variable),
            "state_count": count,
            "kinds": related_kinds,
        })
    return watchlist[:12]


def build_project_implications(states, project, cross_graph_signals):
    if not project:
        return []

    variable_map = build_variable_map(states)
    implications = []
    if "distribution" in variable_map or "integration" in variable_map:
        implications.append(
            f"For {project}, the first release should plug into an existing demand path rather than asking the market to adopt a new destination from scratch."
        )
    if "timing" in variable_map or "market_readiness" in variable_map:
        implications.append(
            f"For {project}, expansion should be gated by adoption signals and counterpart readiness, not by ambition alone."
        )
    if "privacy" in variable_map or "user_control" in variable_map or "trust" in variable_map:
        implications.append(
            f"For {project}, privacy and user control should be designed as visible product promises, because trust is part of the wedge."
        )
    if "infrastructure_shift" in variable_map or "market_thesis" in variable_map:
        implications.append(
            f"For {project}, the strategy should treat the product as emerging infrastructure, which means workflow fit and ecosystem placement are as important as feature novelty."
        )
    if any(signal["variable"] in ("trend", "market_readiness", "distribution", "infrastructure_shift") for signal in cross_graph_signals):
        implications.append(
            f"For {project}, decisions should be tested against more than one knowledge domain, because marketing, adoption, and infrastructure are now visibly entangled."
        )
    return implications[:6]


def implication_from_variable(project_label_text, variable):
    templates = {
        "distribution": f"For {project_label_text}, win the first wedge inside an existing demand path rather than relying on destination behavior from day one.",
        "discoverability": f"For {project_label_text}, make discovery a designed system, because the best offer will still stall if counterparties cannot find it in context.",
        "integration": f"For {project_label_text}, reduce adoption friction by fitting into tools, workflows, and counterpart systems that already exist.",
        "counterparties": f"For {project_label_text}, expansion should be gated by whether counterparties are truly ready, not by how compelling the thesis feels internally.",
        "trust": f"For {project_label_text}, trust should be operationalized as a visible product promise rather than assumed as a background virtue.",
        "privacy": f"For {project_label_text}, privacy and controlled data exposure should be part of the core offer, not only governance language.",
        "user_control": f"For {project_label_text}, give users clear control over participation and data boundaries so the product feels safe to adopt early.",
        "timing": f"For {project_label_text}, treat timing as a first-order variable and avoid broadening before the surrounding market is ready.",
        "market_readiness": f"For {project_label_text}, validate readiness signals before committing to platform breadth or heavy infrastructure bets.",
        "infrastructure_shift": f"For {project_label_text}, behave like emerging infrastructure: workflow fit and system placement matter as much as headline features.",
        "workflow_fit": f"For {project_label_text}, optimize for repeatable workflow fit, because durable adoption compounds through use patterns more than novelty.",
        "systemization": f"For {project_label_text}, codify repeatable systems early so scale does not create incoherence.",
        "clarity": f"For {project_label_text}, sharpen the narrative for each stakeholder group so comprehension becomes part of the wedge.",
        "friction": f"For {project_label_text}, remove onboarding and communication friction before adding more surface area.",
        "stakeholder_alignment": f"For {project_label_text}, make the value legible to every key stakeholder, because misalignment can kill good timing.",
        "community": f"For {project_label_text}, use community and channel participation to seed trust and adoption before formal scale.",
        "social_proof": f"For {project_label_text}, engineer visible proof of use so new counterparties can adopt with less perceived risk.",
    }
    return templates.get(variable, "")


def build_project_transfer_briefs(states, project_targets, cross_graph_signals, project_profiles):
    briefs = []
    for target in project_targets:
        target_id = target["id"]
        scored = []
        for state in states:
            overlap_variables = transfer_overlap_variables(state, target)
            transfer_score = project_transfer_score(state, target_id, target)
            if transfer_score <= 0:
                continue
            relation = transfer_relation(state, target_id, overlap_variables)
            scored.append({
                "state": state,
                "score": transfer_score,
                "overlap_variables": overlap_variables,
                "relation": relation,
            })

        if not scored:
            continue

        scored.sort(
            key=lambda item: (
                -item["score"],
                -TYPE_WEIGHTS.get(item["state"]["type"], 0),
                -item["state"].get("support_count", 1),
                item["state"]["label"],
            )
        )
        selected = scored[:8]
        variable_weights = {}
        imported_from = {}
        relation_counts = {}
        decisions = []
        study = []
        risks = []
        for item in selected:
            state = item["state"]
            relation_counts[item["relation"]] = relation_counts.get(item["relation"], 0) + 1
            for variable in item["overlap_variables"]:
                variable_weights[variable] = variable_weights.get(variable, 0) + item["score"]
            for project_id in state_project_ids(state):
                if project_id and project_id != target_id:
                    imported_from[project_id] = imported_from.get(project_id, 0) + item["score"]
            summary = state["properties"].get("summary", "") or state["label"]
            if state["type"] in ("Decision", "Recommendation"):
                decisions.append(summary)
            elif state["type"] in ("Insight", "Claim"):
                study.append(summary)
            elif state["type"] == "Risk":
                risks.append(summary)

        top_variables = [
            variable
            for variable, _ in sorted(variable_weights.items(), key=lambda item: (-item[1], item[0]))
        ][:5]
        imported_labels = [
            project_label(project_id, project_profiles)
            for project_id, _ in sorted(imported_from.items(), key=lambda item: (-item[1], item[0]))
        ][:4]

        implications = []
        for variable in top_variables:
            implication = implication_from_variable(target["label"], variable)
            if implication and implication not in implications:
                implications.append(implication)

        for signal in cross_graph_signals:
            if signal["variable"] in top_variables and signal["graph_count"] >= 2:
                study.append(
                    f"Compare how `{format_variable(signal['variable'])}` is showing up across {signal['graph_count']} trusted graphs before committing the next expansion move."
                )

        thesis = ""
        if top_variables:
            thesis = (
                f"For {target['label']}, the imported signals are clustering around "
                f"{', '.join(format_variable(variable) for variable in top_variables[:3])}, "
                f"so those should be treated as live operating constraints rather than background context."
            )

        briefs.append({
            "project_id": target_id,
            "project_label": target["label"],
            "thesis": thesis,
            "top_variables": top_variables,
            "imported_from": imported_labels,
            "relation_counts": relation_counts,
            "implications": implications[:5],
            "decisions": dedupe_text(decisions)[:4],
            "study_next": dedupe_text(study)[:4],
            "risks": dedupe_text(risks)[:3],
            "supporting_states": [
                {
                    "type": item["state"]["type"],
                    "label": item["state"]["label"],
                    "graph_label": item["state"]["graph_label"],
                    "relation": item["relation"],
                    "score": item["score"],
                    "overlap_variables": item["overlap_variables"],
                }
                for item in selected[:4]
            ],
        })
    return briefs


def build_graph_coverage(graphs, states, cross_graph_signals):
    counts = {}
    for graph in graphs:
        counts[graph["graph_id"]] = {
            "graph_label": graph["label"],
            "graph_path": str(graph["path"]),
            "trust": graph["trust"],
            "state_count": 0,
            "signal_count": 0,
        }
    for state in states:
        counts[state["graph_id"]]["state_count"] += 1
    for signal in cross_graph_signals:
        for item in signal["evidence"]:
            counts[item["graph_id"]]["signal_count"] += 1
    ordered = list(counts.values())
    ordered.sort(key=lambda item: (-TRUST_SCORES.get(item["trust"], 0), -item["state_count"], -item["signal_count"], item["graph_label"]))
    return ordered


def build_signal_terms(variable, related_states):
    terms = list(DEFAULT_SIGNAL_VARIABLES.get(variable, []))
    if not terms:
        terms.extend(tokenize_search(variable.replace("_", " ")))
    for state in related_states:
        props = state["properties"]
        for item in props.get("state_triggers", []):
            if item.lower() not in GENERIC_SIGNAL_TERMS and item not in terms:
                terms.append(item)
        for token in tokenize_search(state["label"]):
            if token not in GENERIC_SIGNAL_TERMS and token not in terms:
                terms.append(token)
    return terms[:8]


def fetch_signal_evidence(graph, search_text, limit=4):
    with sqlite3.connect(graph["path"], timeout=30) as conn:
        conn.execute("PRAGMA busy_timeout = 30000")
        return fetch_candidates_from_conn(conn, graph, search_text, EVIDENCE_TYPES, limit)


def signal_match_score(node, terms):
    haystack = f"{node['label']} {evidence_text(node)}".lower()
    score = 0
    for term in terms:
        term_l = term.lower()
        if term_l in GENERIC_SIGNAL_TERMS:
            continue
        if term_l in haystack:
            score += 1
            if " " in term_l:
                score += 1
    if node["type"] in ("TranscriptChunk", "Section", "Webpage"):
        score += 1
    if len(evidence_text(node)) > 80:
        score += 1
    return score


def build_cross_graph_signals(graphs, states):
    variable_map = build_variable_map(states)
    signals = []
    for variable, related_states in sorted(variable_map.items(), key=lambda item: (-len(item[1]), item[0]))[:8]:
        terms = build_signal_terms(variable, related_states)
        search_text = " ".join(terms)
        evidence = []
        seen_graphs = set()
        for graph in graphs:
            matches = fetch_signal_evidence(graph, search_text, limit=10)
            if not matches:
                continue
            ranked = []
            for match in matches:
                score = signal_match_score(match, terms)
                if score >= 3:
                    ranked.append((score, match))
            if not ranked:
                continue
            ranked.sort(key=lambda item: (-item[0], item[1]["label"]))
            best = ranked[0][1]
            evidence.append({
                "graph_id": graph["graph_id"],
                "graph_label": graph["label"],
                "graph_path": str(graph["path"]),
                "type": best["type"],
                "label": best["label"],
                "excerpt": evidence_text(best)[:260],
                "stances": sorted(classify_stances(f"{best['label']} {evidence_text(best)}")),
            })
            seen_graphs.add(graph["graph_id"])
        if evidence:
            signals.append({
                "variable": variable,
                "terms": terms,
                "graph_count": len(seen_graphs),
                "evidence": evidence[:4],
            })
    signals.sort(key=lambda item: (-item["graph_count"], item["variable"]))
    return signals


def build_cross_graph_tensions(states, cross_graph_signals):
    tensions = []
    variable_map = build_variable_map(states)
    for variable, related_states in variable_map.items():
        stance_sources = {}
        for state in related_states:
            summary = state["properties"].get("summary", "")
            for stance in classify_stances(f"{state['label']} {summary}"):
                stance_sources.setdefault(stance, set()).add(state["graph_label"])
        signal = next((item for item in cross_graph_signals if item["variable"] == variable), None)
        if signal:
            for evidence in signal["evidence"]:
                for stance in evidence["stances"]:
                    stance_sources.setdefault(stance, set()).add(evidence["graph_label"])

        for stance, opposite in OPPOSITE_STANCES.items():
            if stance in stance_sources and opposite in stance_sources:
                graphs_a = sorted(stance_sources[stance])
                graphs_b = sorted(stance_sources[opposite])
                if graphs_a == graphs_b:
                    continue
                tensions.append({
                    "variable": variable,
                    "stance_a": stance,
                    "stance_b": opposite,
                    "graphs_a": graphs_a,
                    "graphs_b": graphs_b,
                })
        if {"Recommendation", "Decision"} & {s["type"] for s in related_states} and any(s["type"] == "Risk" for s in related_states):
            tensions.append({
                "variable": variable,
                "stance_a": "execution",
                "stance_b": "caution",
                "graphs_a": sorted({s["graph_label"] for s in related_states if s["type"] in ("Recommendation", "Decision")}),
                "graphs_b": sorted({s["graph_label"] for s in related_states if s["type"] == "Risk"}),
            })
    unique = {}
    for tension in tensions:
        pair = sorted([tension["stance_a"], tension["stance_b"]])
        graph_pair = sorted([tuple(tension["graphs_a"]), tuple(tension["graphs_b"])])
        key = (tension["variable"], tuple(pair), tuple(graph_pair))
        unique[key] = tension
    ordered = list(unique.values())
    ordered.sort(key=lambda item: (item["variable"], item["stance_a"], item["stance_b"]))
    return ordered[:10]


def build_synthesis(question, project, states, retired_states, cross_graph_signals, tensions, graphs, project_targets, project_profiles):
    question_terms = tokenize_search(question) + tokenize_search(project or "")
    conclusions = build_nuanced_conclusions(states, question_terms, cross_graph_signals, tensions)
    actions = build_action_map(states, cross_graph_signals)
    watchlist = build_watchlist(states, cross_graph_signals)
    transfer_briefs = build_project_transfer_briefs(states, project_targets, cross_graph_signals, project_profiles)

    core_thesis = ""
    if states:
        preferred = sorted(
            states,
            key=lambda state: (
                -state.get("project_transfer_score", 0),
                -state.get("project_match_score", 0),
                -state.get("decay_score", 0),
                -TYPE_WEIGHTS.get(state["type"], 0),
                -TRUST_SCORES.get(state["graph_trust"], 0),
                state["rank"],
                state["label"],
            ),
        )
        core_thesis = preferred[0]["properties"].get("summary", "") or preferred[0]["label"]

    return {
        "question": question,
        "project": project or "",
        "generated_at": datetime.now().isoformat(),
        "core_thesis": core_thesis,
        "nuanced_conclusions": conclusions,
        "project_implications": build_project_implications(states, project or "", cross_graph_signals),
        "actions_now": actions["now"],
        "study_next": actions["later"],
        "risks": actions["risks"],
        "watch_variables": watchlist,
        "cross_graph_signals": cross_graph_signals,
        "cross_graph_tensions": tensions,
        "project_transfer_briefs": transfer_briefs,
        "graph_coverage": build_graph_coverage(graphs, states, cross_graph_signals),
        "retired_states": retired_states,
    }


def persist_run(snapshot_conn, query_key, question, project, synthesis, states):
    ensure_reasoning_tables(snapshot_conn)
    run_id = stable_hash([query_key, synthesis["generated_at"], question, project or ""])
    c = snapshot_conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO reasoning_runs(run_id,query_key,question,project,created_at,synthesis_json) "
        "VALUES(?,?,?,?,?,?)",
        (run_id, query_key, question, project or "", synthesis["generated_at"], json.dumps(synthesis)),
    )
    for state in states:
        payload = {
            "label": state["label"],
            "type": state["type"],
            "summary": state["properties"].get("summary", ""),
            "state_change": state.get("state_change", "new"),
            "graph_label": state["graph_label"],
        }
        c.execute(
            "INSERT OR REPLACE INTO reasoning_state_snapshots(run_id,query_key,state_key,state_signature,created_at,payload_json) "
            "VALUES(?,?,?,?,?,?)",
            (
                run_id,
                query_key,
                state["state_snapshot_key"],
                state.get("state_signature") or state_signature(state),
                synthesis["generated_at"],
                json.dumps(payload),
            ),
        )
    snapshot_conn.commit()
    return run_id


def gather_graph_states(graph, question_text, question_terms, project_ids, limit):
    with sqlite3.connect(graph["path"], timeout=30) as conn:
        conn.execute("PRAGMA busy_timeout = 30000")
        states = fetch_candidates_from_conn(conn, graph, question_text, STATE_TYPES, max(limit * 3, limit))
        states.extend(fetch_project_tagged_states_from_conn(conn, graph, project_ids, max(limit * 3, limit)))
        evidence = fetch_candidates_from_conn(conn, graph, question_text, EVIDENCE_TYPES, max(limit * 4, limit * 2))
        states.extend(fetch_linked_states_from_conn(conn, graph, evidence[:max(limit, 6)]))
        if not states:
            states = fetch_candidates_from_conn(conn, graph, "", STATE_TYPES, limit)
        states = dedupe_states(states)
        for state in states:
            state["state_snapshot_key"] = stable_hash([state["graph_path"], state["properties"].get("state_key") or state["id"]])
            state["evidence"] = select_supporting_evidence(conn, graph, state, question_terms, limit=3)
            related_nodes = fetch_supporting_nodes_from_conn(conn, graph, state["source_url"], limit=64)
            source_dt = source_reference_datetime(related_nodes)
            state["source_reference_at"] = source_dt.isoformat() if source_dt else ""
            state["project_match_score"] = project_match_score(state, project_ids)
        states.sort(
            key=lambda state: (
                -state.get("project_match_score", 0),
                -TYPE_WEIGHTS.get(state["type"], 0),
                -TRUST_SCORES.get(state["graph_trust"], 0),
                0 if state.get("evidence") else 1,
                state["rank"],
                state["label"],
            )
        )
        return states


def build_reasoned_state_view(graphs, question, project, limit, snapshot_db):
    question_text = question if not project else f"{question} {project}"
    question_terms = tokenize_search(question_text)
    project_profiles = load_project_profiles()
    project_targets = resolve_project_targets(project, project_profiles)
    project_ids = [target["id"] for target in project_targets]
    all_states = []
    for graph in graphs:
        all_states.extend(gather_graph_states(graph, question_text, question_terms, project_ids, limit))

    all_states = collapse_equivalent_states(all_states)
    for state in all_states:
        state.update(build_decay_metrics(state))
        state["project_match_score"] = project_match_score(state, project_ids)
        transfer_hits = []
        for target in project_targets:
            transfer_score = project_transfer_score(state, target["id"], target)
            overlap_variables = transfer_overlap_variables(state, target)
            relation = transfer_relation(state, target["id"], overlap_variables)
            if transfer_score <= 0:
                continue
            transfer_hits.append({
                "project_id": target["id"],
                "project_label": target["label"],
                "score": transfer_score,
                "relation": relation,
                "overlap_variables": overlap_variables,
            })
        transfer_hits.sort(key=lambda item: (-item["score"], item["project_label"]))
        state["project_transfer_hits"] = transfer_hits
        state["project_transfer_score"] = transfer_hits[0]["score"] if transfer_hits else 0
    all_states.sort(
        key=lambda state: (
            -state.get("project_transfer_score", 0),
            -state.get("project_match_score", 0),
            -state.get("decay_score", 0),
            -TYPE_WEIGHTS.get(state["type"], 0),
            -TRUST_SCORES.get(state["graph_trust"], 0),
            -state.get("support_count", 1),
            0 if state.get("evidence") else 1,
            state["rank"],
            state["label"],
        )
    )
    states = all_states[:limit]
    query_key = stable_hash([
        str(question_text).lower().strip(),
        *sorted(str(graph["path"]) for graph in graphs),
    ])

    snapshot_conn = sqlite3.connect(snapshot_db)
    try:
        ensure_reasoning_tables(snapshot_conn)
        retired_states = compare_with_previous(snapshot_conn, query_key, states)
        cross_graph_signals = build_cross_graph_signals(graphs, states)
        tensions = build_cross_graph_tensions(states, cross_graph_signals)
        synthesis = build_synthesis(
            question,
            project,
            states,
            retired_states,
            cross_graph_signals,
            tensions,
            graphs,
            project_targets,
            project_profiles,
        )
        run_id = persist_run(snapshot_conn, query_key, question, project, synthesis, states)
    finally:
        snapshot_conn.close()

    synthesis["run_id"] = run_id
    synthesis["query_key"] = query_key
    synthesis["snapshot_db"] = str(Path(snapshot_db).resolve())
    return {
        "synthesis": synthesis,
        "states": states,
    }


def format_reasoning(result):
    synthesis = result["synthesis"]
    states = result["states"]
    lines = []
    lines.append(f"Question: {synthesis['question']}")
    if synthesis["project"]:
        lines.append(f"Project context: {synthesis['project']}")
    if synthesis["core_thesis"]:
        lines.append("")
        lines.append(f"Core thesis: {synthesis['core_thesis']}")

    if synthesis["nuanced_conclusions"]:
        lines.append("")
        lines.append("Nuanced conclusions:")
        for item in synthesis["nuanced_conclusions"]:
            lines.append(f"- {item}")

    if synthesis["project_implications"]:
        lines.append("")
        lines.append("Project implications:")
        for item in synthesis["project_implications"]:
            lines.append(f"- {item}")

    if synthesis.get("project_transfer_briefs"):
        lines.append("")
        lines.append("Project transfer briefs:")
        for brief in synthesis["project_transfer_briefs"]:
            lines.append(f"{brief['project_label']}:")
            if brief.get("thesis"):
                lines.append(f"- thesis: {brief['thesis']}")
            if brief.get("imported_from"):
                lines.append(f"- imported from: {', '.join(brief['imported_from'])}")
            if brief.get("top_variables"):
                lines.append(
                    f"- transfer variables: {', '.join(format_variable(variable) for variable in brief['top_variables'])}"
                )
            for item in brief.get("implications", [])[:3]:
                lines.append(f"- implication: {item}")
            for item in brief.get("decisions", [])[:2]:
                lines.append(f"- decision: {item}")
            for item in brief.get("study_next", [])[:2]:
                lines.append(f"- study: {item}")
            for item in brief.get("risks", [])[:1]:
                lines.append(f"- risk: {item}")

    if synthesis["actions_now"]:
        lines.append("")
        lines.append("Actions now:")
        for item in synthesis["actions_now"]:
            lines.append(f"- {item}")

    if synthesis["study_next"]:
        lines.append("")
        lines.append("Study next:")
        for item in synthesis["study_next"]:
            lines.append(f"- {item}")

    if synthesis["risks"]:
        lines.append("")
        lines.append("Risks:")
        for item in synthesis["risks"]:
            lines.append(f"- {item}")

    if synthesis["watch_variables"]:
        lines.append("")
        lines.append("Watch variables:")
        for item in synthesis["watch_variables"]:
            kinds = ", ".join(item["kinds"]) if item["kinds"] else "signals"
            lines.append(f"- {item['label']} ({item['state_count']} signals; {kinds})")

    if synthesis["cross_graph_signals"]:
        lines.append("")
        lines.append("Cross-graph signals:")
        for signal in synthesis["cross_graph_signals"][:6]:
            graph_names = ", ".join(item["graph_label"] for item in signal["evidence"][:3])
            lines.append(f"- {format_variable(signal['variable'])}: {signal['graph_count']} graphs ({graph_names})")

    if synthesis["cross_graph_tensions"]:
        lines.append("")
        lines.append("Cross-graph tensions:")
        for tension in synthesis["cross_graph_tensions"][:6]:
            lines.append(
                f"- {format_variable(tension['variable'])}: {tension['stance_a']} vs {tension['stance_b']} "
                f"({', '.join(tension['graphs_a'])} <> {', '.join(tension['graphs_b'])})"
            )

    if synthesis["graph_coverage"]:
        lines.append("")
        lines.append("Graphs consulted:")
        for graph in synthesis["graph_coverage"]:
            lines.append(
                f"- {graph['graph_label']} [{graph['trust']}] "
                f"(states: {graph['state_count']}, signals: {graph['signal_count']})"
            )

    lines.append("")
    lines.append("Surfaced states:")
    for state in states:
        props = state["properties"]
        marker = state.get("state_change", "new")
        lines.append(f"- [{state['type']}] {state['label']} [{marker}] from {state['graph_label']}")
        if props.get("summary"):
            lines.append(f"  summary: {props['summary']}")
        if props.get("state_variables"):
            lines.append(f"  variables: {', '.join(props['state_variables'])}")
        if props.get("project_tag_labels"):
            primary = props.get("project_primary_label") or props.get("project_primary", "")
            project_line = ", ".join(props["project_tag_labels"][:4])
            if primary:
                lines.append(f"  projects: {project_line} (primary: {primary})")
            else:
                lines.append(f"  projects: {project_line}")
        if state.get("project_match_score", 0) > 0:
            lines.append(f"  project match: {state['project_match_score']}")
        if state.get("freshness_status"):
            freshness_line = f"  freshness: {state['freshness_status']}"
            if state.get("age_days") is not None:
                freshness_line += f" ({state['age_days']}d old"
                freshness_line += f"; decay {state.get('decay_score', 0)})"
            else:
                freshness_line += f" (decay {state.get('decay_score', 0)})"
            lines.append(freshness_line)
        if state.get("project_transfer_hits"):
            best_hit = state["project_transfer_hits"][0]
            overlap = ", ".join(format_variable(variable) for variable in best_hit.get("overlap_variables", [])[:4])
            detail = f"  transfer: {best_hit['project_label']} via {best_hit['relation']}"
            if overlap:
                detail += f" ({overlap})"
            detail += f" score {best_hit['score']}"
            lines.append(detail)
        if state.get("support_count", 1) > 1:
            lines.append(
                f"  support: {state['support_count']} sources across {', '.join(state.get('supporting_graphs', []))}"
            )
        if state.get("evidence"):
            best = state["evidence"][0]
            time_window = ""
            if best.get("start_formatted") or best.get("end_formatted"):
                time_window = f" ({best.get('start_formatted', '')}-{best.get('end_formatted', '')})".rstrip("-")
            lines.append(f"  evidence: [{best['type']}] {best['label']}{time_window}")
            if best.get("excerpt"):
                lines.append(f"  excerpt: {best['excerpt'][:240]}...")

    if synthesis["retired_states"]:
        lines.append("")
        lines.append("Retired states:")
        for state in synthesis["retired_states"]:
            graph_label = f" from {state['graph_label']}" if state.get("graph_label") else ""
            lines.append(f"- [{state['type']}] {state['label']}{graph_label}")

    lines.append("")
    lines.append(f"Run id: {synthesis['run_id']}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Reason over one or more media knowledge graphs")
    parser.add_argument("db_path", help="Path to the primary graph.db")
    parser.add_argument("question", help="Strategic question to reason about")
    parser.add_argument("--project", default="", help="Optional project context such as theFOREST or theSOUK")
    parser.add_argument("--limit", type=int, default=12, help="Max surfaced states")
    parser.add_argument("--extra-graph", action="append", default=[], help="Additional graph.db paths to consult")
    parser.add_argument("--graph-root", action="append", default=[], help="Roots to scan recursively for graph.db files")
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY), help="Trusted graph registry JSON")
    parser.add_argument("--snapshot-db", default=str(DEFAULT_SNAPSHOT_DB), help="Central reasoning snapshot database")
    parser.add_argument("--include-untrusted", action="store_true", help="Also include untrusted graphs")
    parser.add_argument("--json", action="store_true", help="Return JSON")
    args = parser.parse_args()

    primary = Path(args.db_path)
    if not primary.exists():
        print(f"ERROR: Not found: {primary}")
        sys.exit(1)

    graphs = discover_graphs(
        primary_db=primary,
        extra_graphs=args.extra_graph,
        graph_roots=args.graph_root,
        registry_path=args.registry,
        include_untrusted=args.include_untrusted,
    )
    if not graphs:
        print("ERROR: No graphs available for reasoning.")
        sys.exit(1)

    result = build_reasoned_state_view(
        graphs=graphs,
        question=args.question,
        project=args.project,
        limit=args.limit,
        snapshot_db=args.snapshot_db,
    )

    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(format_reasoning(result))


if __name__ == "__main__":
    main()
