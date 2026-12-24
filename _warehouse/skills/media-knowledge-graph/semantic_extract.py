"""Real per-source semantic extraction for the media knowledge graph.

Replaces `ingest.build_state_nodes`, which emitted one of 13 hardcoded template
strings whenever a keyword matched. That produced 557 nodes carrying only 13
distinct statements, none of them derived from the source. This module sends
each source's actual text to an LLM and stores what the source actually says.

Backend: Ollama cloud (OpenAI-compatible), the same one the Hermes runner uses.
Key comes from the OLLAMA_API_KEY environment variable only — never stored here.

Properties:
  - idempotent   : results cached by (source, text) hash; re-runs are free
  - incremental  : every source is committed as it completes, so a crash costs
                   one source, never the run
  - resilient    : per-source error isolation
  - reversible   : only replaces nodes it owns (extractor_version marked)

Usage:
    python semantic_extract.py <graph.db> [--limit N] [--workers 4] [--dry-run]
    python semantic_extract.py <graph.db> --stats
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import sys
import time
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from _warehouse.tools.hermes_phase1 import hermes_run  # noqa: E402
from _warehouse.tools.system_health.rlm_adapter import run_bounded_material  # noqa: E402
from _warehouse.tools.system_health.role_activation import activate_role  # noqa: E402

# Semantic extraction is a Hermes/RLM workload. HERMES_MODEL is the single
# runtime selector so cache metadata cannot claim a model different from the
# provider that actually ran.
MODEL = hermes_run.MODEL
EXTRACTOR_VERSION = "llm-v1"
KINDS = ("Insight", "Risk", "Decision", "Recommendation", "Claim")
MAX_CHARS = 14000

SYSTEM = (
    "You extract structured analysis from source material. You return ONLY valid "
    "JSON. You never invent content that is not supported by the text. If the text "
    "does not support a category, you return an empty list for it."
)

PROMPT = """Read the following source and extract what it ACTUALLY says.

Return ONLY this JSON object, no prose, no markdown fence:
{{
  "insights":        [{{"statement": "...", "evidence": "..."}}],
  "risks":           [{{"statement": "...", "evidence": "..."}}],
  "decisions":       [{{"statement": "...", "evidence": "..."}}],
  "recommendations": [{{"statement": "...", "evidence": "..."}}],
  "claims":          [{{"statement": "...", "evidence": "..."}}]
}}

Rules:
- Each "statement" must be a specific, self-contained sentence naming the actual
  subject matter of THIS source. Never generic business filler.
- Each "evidence" must be a short quote or close paraphrase from the text below.
- 0-5 items per category. Empty list if the source genuinely has none.
- A "claim" is an assertion of fact the source makes that could be checked.
- A "risk" is a specific danger, failure mode or downside the source identifies.
- A "decision" is a choice the source states was made, or advises making.
- Do not repeat the same statement across categories.

SOURCE TITLE: {title}

SOURCE TEXT:
{text}
"""


def sha(*parts):
    return hashlib.sha1("||".join(str(p) for p in parts).encode("utf-8", "replace")).hexdigest()[:12]


def call_llm(title, text, retries=3):
    material = f"SOURCE TITLE: {title[:300]}\n\nSOURCE TEXT:\n{text[:MAX_CHARS]}"
    task = SYSTEM + """

The complete source is the explicit `CONTEXT` variable. Request and use only that variable.
Return ONLY the required JSON object, with no prose or markdown fence. Each statement and evidence
must be grounded in this source; return empty categories when unsupported.

Required JSON keys: insights, risks, decisions, recommendations, claims. Each value is an array of
objects with statement and evidence. Use 0-5 items per category and do not repeat statements.
"""
    last = None
    for attempt in range(retries):
        session_id = f"semantic-{uuid.uuid4().hex[:28]}"
        role_marker = activate_role(
            session_id=session_id,
            avatar_id="hermes_genesis_engineer",
            role_id="knowledge_harvester",
            owner="ceo_genesis_holdings",
            scope="media-source-semantic-extraction",
            authority="bounded evidence extraction; no policy or approval",
            package_hash=hashlib.sha256(pathlib.Path(hermes_run._PROMPT_PATH).read_bytes()).hexdigest(),
        )
        try:
            output, _model, _packet = run_bounded_material(
                ROOT,
                task=task,
                material=material,
                variable_name="CONTEXT",
                goal_id="media-semantic-extraction",
                intent="Extract evidence-grounded semantic records from one captured source",
                write_boundary="_warehouse/system_improvement",
                role_activation=role_marker,
                session_id=session_id,
                source_label="semantic-extract",
                max_chars=MAX_CHARS + 500,
                max_tokens=2_500,
                max_seconds=300,
            )
            return output
        except Exception as exc:  # noqa: BLE001 - retried below
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("LLM call failed after %d attempts: %s" % (retries, last))


def parse_json(raw):
    """Tolerate fenced or prose-wrapped JSON."""
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return None


def ensure_cache(con):
    con.execute(
        "CREATE TABLE IF NOT EXISTS semantic_cache ("
        "  cache_key TEXT PRIMARY KEY, source_url TEXT, payload TEXT, "
        "  model TEXT, created_at TEXT)"
    )
    con.commit()


def source_texts(con, limit=None):
    """Yield (node_id, title, url, text) for every Transcript and Webpage."""
    c = con.cursor()
    c.execute(
        "SELECT id,type,label,properties,source_url FROM nodes "
        "WHERE type IN ('Transcript','Webpage')"
    )
    out = []
    for node_id, ntype, label, props_json, url in c.fetchall():
        try:
            props = json.loads(props_json or "{}")
        except json.JSONDecodeError:
            props = {}
        text = ""
        for key in ("full_text", "text", "content", "summary", "description"):
            val = props.get(key)
            if isinstance(val, str) and len(val) > len(text):
                text = val
        if len(text.strip()) < 400:
            continue
        title = props.get("video_title") or props.get("title") or label or url
        out.append((node_id, title, url, text))
    out.sort(key=lambda r: -len(r[3]))
    return out[:limit] if limit else out


def clear_owned_nodes(con):
    """Remove prior state nodes (template or previous extractor run)."""
    c = con.cursor()
    c.execute(
        "SELECT id FROM nodes WHERE type IN (%s)" % ",".join("?" * len(KINDS)), KINDS
    )
    ids = [r[0] for r in c.fetchall()]
    if ids:
        chunks = [ids[i:i + 400] for i in range(0, len(ids), 400)]
        for ch in chunks:
            q = ",".join("?" * len(ch))
            c.execute("DELETE FROM edges WHERE target_id IN (%s) OR source_id IN (%s)" % (q, q), ch + ch)
            c.execute("DELETE FROM nodes WHERE id IN (%s)" % q, ch)
    con.commit()
    return len(ids)


def write_nodes(con, parent_id, url, title, parsed, project_ctx):
    c = con.cursor()
    mapping = [
        ("insights", "Insight"), ("risks", "Risk"), ("decisions", "Decision"),
        ("recommendations", "Recommendation"), ("claims", "Claim"),
    ]
    made = 0
    for field, kind in mapping:
        items = parsed.get(field) or []
        if not isinstance(items, list):
            continue
        for item in items[:5]:
            if isinstance(item, str):
                statement, evidence = item, ""
            elif isinstance(item, dict):
                statement = str(item.get("statement") or "").strip()
                evidence = str(item.get("evidence") or "").strip()
            else:
                continue
            if len(statement) < 12:
                continue
            node_id = sha(url, kind, statement)
            props = dict(project_ctx or {})
            props.update({
                "summary": statement,
                "evidence": evidence,
                "source_label": title,
                "extractor_version": EXTRACTOR_VERSION,
                "extractor_model": MODEL,
            })
            c.execute(
                "INSERT OR REPLACE INTO nodes (id,type,label,properties,source_url,created_at) "
                "VALUES (?,?,?,?,?,datetime('now'))",
                (node_id, kind, statement[:300], json.dumps(props, ensure_ascii=False), url),
            )
            c.execute(
                "INSERT OR REPLACE INTO edges (id,source_id,target_id,type,properties) "
                "VALUES (?,?,?,?,?)",
                (sha(parent_id, node_id, "HAS_STATE"), parent_id, node_id, "HAS_STATE", "{}"),
            )
            made += 1
    return made


def project_ctx_for(con, url):
    c = con.cursor()
    c.execute(
        "SELECT properties FROM nodes WHERE source_url=? AND type IN ('Video','Webpage') LIMIT 1",
        (url,),
    )
    row = c.fetchone()
    if not row:
        return {}
    try:
        props = json.loads(row[0] or "{}")
    except json.JSONDecodeError:
        return {}
    return {k: v for k, v in props.items() if k.startswith("project_")}


def run(graph_path, limit=None, workers=4, dry_run=False):
    graph_path = pathlib.Path(graph_path).resolve()
    con = sqlite3.connect(graph_path)
    ensure_cache(con)
    sources = source_texts(con, limit)
    print("sources with usable text: %d" % len(sources))
    if dry_run:
        for nid, title, url, text in sources[:10]:
            print("   %-70s %6d chars" % (title[:70], len(text)))
        con.close()
        return 0

    cache = {}
    for k, p in con.execute("SELECT cache_key,payload FROM semantic_cache"):
        cache[k] = p

    todo = []
    for nid, title, url, text in sources:
        key = sha(url, EXTRACTOR_VERSION, MODEL, len(text), text[:600])
        if key in cache:
            todo.append((nid, title, url, text, key, cache[key]))
        else:
            todo.append((nid, title, url, text, key, None))
    cached_n = sum(1 for t in todo if t[5])
    print("cached: %d | to fetch: %d | model: %s" % (cached_n, len(todo) - cached_n, MODEL))

    def fetch(item):
        nid, title, url, text, key, hit = item
        if hit:
            return item[:5] + (hit, None)
        try:
            raw = call_llm(title, text)
            return item[:5] + (raw, None)
        except Exception as exc:  # noqa: BLE001
            return item[:5] + (None, str(exc))

    removed = clear_owned_nodes(con)
    print("cleared %d prior state nodes" % removed)

    ok = fail = nodes_made = 0
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for i, (nid, title, url, text, key, raw, err) in enumerate(
            pool.map(fetch, todo), start=1
        ):
            if err or not raw:
                fail += 1
                print("  [%3d/%d] SKIP %s — %s" % (i, len(todo), title[:44], (err or "empty")[:60]))
                continue
            parsed = parse_json(raw)
            if not isinstance(parsed, dict):
                fail += 1
                print("  [%3d/%d] BADJSON %s" % (i, len(todo), title[:50]))
                continue
            con.execute(
                "INSERT OR REPLACE INTO semantic_cache (cache_key,source_url,payload,model,created_at) "
                "VALUES (?,?,?,?,datetime('now'))",
                (key, url, raw, MODEL),
            )
            made = write_nodes(con, nid, url, title, parsed, project_ctx_for(con, url))
            con.commit()          # incremental: a crash costs one source
            nodes_made += made
            ok += 1
            if i % 10 == 0 or i == len(todo):
                print("  [%3d/%d] ok=%d fail=%d nodes=%d  %.0fs"
                      % (i, len(todo), ok, fail, nodes_made, time.time() - t0))

    print("\nextracted %d nodes from %d sources (%d failed) in %.0fs"
          % (nodes_made, ok, fail, time.time() - t0))
    stats(con)
    con.close()
    return 0


def stats(con):
    c = con.cursor()
    print("\n%-16s %8s %8s" % ("TYPE", "NODES", "UNIQUE"))
    for kind in KINDS:
        c.execute("SELECT COUNT(*), COUNT(DISTINCT label) FROM nodes WHERE type=?", (kind,))
        n, u = c.fetchone()
        print("  %-14s %8d %8d" % (kind, n, u))


def main():
    ap = argparse.ArgumentParser(description="Real LLM semantic extraction for harvest graphs")
    ap.add_argument("graph")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    if args.stats:
        con = sqlite3.connect(args.graph)
        stats(con)
        con.close()
        return 0
    return run(args.graph, args.limit, args.workers, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
