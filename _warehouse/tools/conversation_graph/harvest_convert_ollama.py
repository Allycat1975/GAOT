#!/usr/bin/env python3
"""
Hermes/RLM-backed harvest conversion for Genesis conversation graph queues.

Processes QUEUE_*.md, HERMES_*.md, and CEO_DELEGATED_*.md files, writes graph nodes, appends direct
index links, updates index freshness fields, and moves completed queue files into
harvest_queue/_processed.

Secret handling: use process injection first, then Windows Credential Manager.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _warehouse.tools.hermes_phase1 import hermes_run  # noqa: E402
from _warehouse.tools.system_health.beads_session_store import (  # noqa: E402
    append_message,
    close_session,
    create_session,
)
from _warehouse.tools.system_health.rlm_control import WorkerBudget, make_context_variable, make_packet  # noqa: E402
from _warehouse.tools.system_health.role_activation import activate_role  # noqa: E402

MODEL_DEFAULT = hermes_run.MODEL

NODE_FOLDERS = {
    "decision": "decisions",
    "context": "context",
    "insight": "insights",
    "method": "methods",
    "lesson": "lessons",
}

CONVERSION_PROMPT = """You are the Genesis Holdings knowledge-graph harvester. Convert raw
conversation harvest material into a SMALL set of high-value, durable knowledge nodes.

Most material is routine operational noise. Skip task-notification dumps, tool echoes, generic
status chatter, repeated briefing text, and anything that does not establish durable knowledge.

Create a node only when the material genuinely establishes one of:
- decision: a Guardian decision made or confirmed
- context: durable background about a company, market, person, system, or product
- insight: a strategic insight that changed direction or created leverage
- method: a validated workflow or technique
- lesson: a what-worked or what-failed pattern worth remembering

Quality bar: prefer 1-5 excellent nodes over many weak nodes. Assert only what the text supports.

Return zero or more node blocks in exactly this format. No markdown fences and no prose outside
the blocks.

@@@NODE
type: decision|context|insight|method|lesson
name: short-kebab-case-slug
tags: comma, separated, tags
relevance: comma, separated, avatar slugs
strength: <integer 1-10>
workspace: genesis_holdings|agora|lex|ip_access|temenos|research|jvc
date: YYYY-MM-DD
hook: one-line index summary
body: 2-6 crisp sentences on one line
@@@END

If nothing in this file is worth capturing, return exactly: NONE

Harvest material:
---
"""

SENSITIVE_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
     "[REDACTED PRIVATE KEY]"),
    (re.compile(r"\b(?:sk|ghp|github_pat|ollama)[-_][A-Za-z0-9_-]{20,}\b", re.I),
     "[REDACTED TOKEN]"),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{25,}\b"), "[REDACTED API KEY]"),
    (re.compile(r"(?im)\b(api[_ -]?key|token|password|secret)\s*[:=]\s*[^\s,;]+"),
     r"\1=[REDACTED]"),
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
     "[REDACTED EMAIL]"),
    (re.compile(r"(?i)C:\\Users\\[^\\\s]+"), "C:/Users/[REDACTED-USER]"),
]


def sanitize_for_cloud(text: str) -> tuple[str, int]:
    """Remove common credentials and personal identifiers before a bounded cloud call."""
    redactions = 0
    sanitized = text
    for pattern, replacement in SENSITIVE_PATTERNS:
        sanitized, count = pattern.subn(replacement, sanitized)
        redactions += count
    return sanitized, redactions


def has_valid_export_approval(queue_file: Path) -> tuple[bool, str]:
    """Require a per-file, hash-bound approval before any queue content leaves the machine."""
    manifest = queue_file.with_suffix(queue_file.suffix + ".export-approved.json")
    if not manifest.exists():
        return False, "no export-approval manifest"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"invalid manifest: {exc}"
    digest = hashlib.sha256(queue_file.read_bytes()).hexdigest()
    if data.get("approved") is not True:
        return False, "manifest is not approved"
    if data.get("sha256") != digest:
        return False, "manifest hash does not match current file"
    if not data.get("approved_by") or not data.get("approved_at"):
        return False, "manifest lacks approver evidence"
    return True, str(manifest)


def existing_slugs(graph_dir: Path) -> set[str]:
    slugs: set[str] = set()
    for folder in NODE_FOLDERS.values():
        for file_path in (graph_dir / folder).glob("*.md"):
            slugs.add(file_path.stem)
    return slugs


def slugify(value: str) -> str:
    value = value.strip().lower().replace(" ", "-").replace("_", "-")
    value = re.sub(r"[^a-z0-9-]", "", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value[:90]


def parse_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_node_blocks(text: str) -> list[dict]:
    if text.strip().upper() == "NONE":
        return []
    nodes: list[dict] = []
    for block in re.split(r"@@@NODE", text):
        block = block.split("@@@END")[0].strip()
        if not block or ":" not in block:
            continue
        node: dict = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            key = key.strip().lower()
            value = value.strip()
            if key in {"type", "name", "workspace", "date", "hook", "body"}:
                node[key] = value
            elif key == "tags":
                node["tags"] = parse_list(value)
            elif key == "relevance":
                node["relevance"] = parse_list(value)
            elif key == "strength":
                try:
                    node["strength"] = int(re.sub(r"[^0-9]", "", value) or "6")
                except ValueError:
                    node["strength"] = 6
        if node.get("type") and node.get("name") and node.get("body"):
            nodes.append(node)
    return nodes


def call_hermes_rlm(root: Path, queue_file: Path, model: str, sanitized_text: str) -> list[dict]:
    """Convert one approved queue file through the bounded Hermes/RLM variable path."""
    root = root.resolve()
    temporary_dir = root / "_warehouse/system_improvement/.rlm_harvest_inputs"
    temporary_dir.mkdir(parents=True, exist_ok=True)
    temporary = temporary_dir / f"{queue_file.stem}-{uuid.uuid4().hex}.txt"
    temporary.write_text(sanitized_text[:80_000], encoding="utf-8")
    session_id = str(uuid.uuid4())
    role_activation = activate_role(
        session_id=session_id,
        avatar_id="hermes_genesis_engineer",
        role_id="hermes_genesis_engineer",
        owner="ceo_genesis_holdings",
        scope="approved-harvest-conversion",
        authority="bounded-node-proposals-only",
        package_hash=hashlib.sha256(Path(hermes_run._PROMPT_PATH).read_bytes()).hexdigest(),
    )
    session = create_session(
        root,
        session_id,
        f"harvest-conversion:{queue_file.name}",
        "ceo_genesis_holdings",
        max_messages=20,
        max_message_chars=100_000,
        role_activation=role_activation,
    )
    append_message(root, session_id, "operator", f"Convert approved queue file {queue_file.name}.", role_activation=role_activation)
    try:
        if model != hermes_run.MODEL:
            hermes_run.MODEL = model
        variable = make_context_variable(
            root,
            "harvest_material",
            temporary.relative_to(root).as_posix(),
            max_chars=80_000,
        )
        packet = make_packet(
            goal_id="approved-harvest-conversion",
            intent=f"Convert {queue_file.name} into a small set of durable node proposals.",
            context_refs=[variable],
            output_contract={"format": "node-blocks", "approval": "separate-acceptance-required"},
            write_boundary="_warehouse/system_improvement",
            budget=WorkerBudget(max_depth=1, max_children=1, max_seconds=300, max_output_chars=20_000),
            role_activation=role_activation,
        )
        content, _ = hermes_run.run_hermes_rlm(
            CONVERSION_PROMPT,
            root,
            packet,
            ["harvest_material"],
            max_tokens=4_096,
        )
        append_message(root, session_id, "worker", content, role_activation=role_activation)
        close_session(root, session_id, "completed")
        return parse_node_blocks(content)
    except Exception as exc:
        try:
            append_message(
                root,
                session_id,
                "system",
                json.dumps({"status": "failed", "error": str(exc)[:2_000]}),
                role_activation=role_activation,
            )
            close_session(root, session_id, "failed")
        finally:
            raise
    # Retain the sanitized variable source for replay and evidence inspection.
    # The queue source is separately retained/moved by the caller; deleting this
    # RLM input would make the Beads record impossible to replay against.


def write_node(graph_dir: Path, node: dict, source_file: str, seen: set[str]) -> tuple[str, str] | None:
    node_type = node.get("type", "").lower()
    folder = NODE_FOLDERS.get(node_type)
    if not folder:
        return None
    slug = slugify(node.get("name", ""))
    if not slug or slug in seen:
        return None
    seen.add(slug)
    tags = node.get("tags", [])
    relevance = node.get("relevance") or ["ceo_genesis_holdings"]
    strength = max(1, min(10, int(node.get("strength", 6))))
    date = node.get("date") or datetime.now().strftime("%Y-%m-%d")
    workspace = node.get("workspace") or "genesis_holdings"
    hook = node.get("hook") or slug
    body = node.get("body", "").strip()
    content = (
        "---\n"
        f"name: {slug}\n"
        f"type: {node_type}\n"
        f"tags: [{', '.join(tags)}]\n"
        f"relevance: [{', '.join(relevance)}]\n"
        f"strength: {strength}\n"
        f"date: {date}\n"
        f"workspace: {workspace}\n"
        "status: pending-approval\n"
        f"source: harvest_convert_ollama.py from {source_file}\n"
        "---\n\n"
        f"# {hook}\n\n"
        f"{body}\n"
    )
    out_path = graph_dir / folder / f"{slug}.md"
    out_path.write_text(content, encoding="utf-8")
    return folder, slug


def update_index(graph_dir: Path, created: list[tuple[str, str, str]]) -> None:
    if not created:
        return
    index = graph_dir / "CONVERSATION_GRAPH_INDEX.md"
    text = index.read_text(encoding="utf-8", errors="replace")
    today = datetime.now().strftime("%Y-%m-%d")
    total = sum(len(list((graph_dir / folder).glob("*.md"))) for folder in NODE_FOLDERS.values())

    text = re.sub(r"last_updated:\s*\d{4}-\d{2}-\d{2}", f"last_updated: {today}", text, count=1)
    text = re.sub(r"total_nodes:\s*\d+", f"total_nodes: {total}", text, count=1)

    lines = [
        "",
        "---",
        "",
        f"## OLLAMA HARVEST CONVERSION UPDATE - {today}",
        "",
        "New pending-approval nodes converted from harvest queue files:",
        "",
    ]
    for folder, slug, source in created:
        lines.append(f"- [{slug}]({folder}/{slug}.md) - source: `{source}`")
    lines.append("")
    index.write_text(text.rstrip() + "\n" + "\n".join(lines), encoding="utf-8")


def move_processed(queue_file: Path, processed_dir: Path) -> None:
    processed_dir.mkdir(exist_ok=True)
    target = processed_dir / queue_file.name
    if target.exists():
        target = processed_dir / f"{queue_file.stem}_{datetime.now().strftime('%H%M%S')}{queue_file.suffix}"
    shutil.move(str(queue_file), str(target))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue-dir", required=True)
    parser.add_argument("--graph-dir", required=True)
    parser.add_argument("--model", default=MODEL_DEFAULT)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keep-queue-files", action="store_true")
    args = parser.parse_args()

    queue_dir = Path(args.queue_dir)
    graph_dir = Path(args.graph_dir)
    queued_files = sorted(
        list(queue_dir.glob("QUEUE_*.md"))
        + list(queue_dir.glob("HERMES_*.md"))
        + list(queue_dir.glob("CEO_DELEGATED_*.md"))
    )
    files: list[Path] = []
    for queue_file in queued_files:
        approved, evidence = has_valid_export_approval(queue_file)
        if approved:
            files.append(queue_file)
        else:
            print(f"[hold] {queue_file.name}: {evidence}")
    if args.limit:
        files = files[: args.limit]

    print(f"Model: {args.model}")
    print(f"Queue files: {len(queued_files)}; export-approved: {len(files)}")
    if args.dry_run:
        for queue_file in files:
            text = queue_file.read_text(encoding="utf-8", errors="replace")
            _, redactions = sanitize_for_cloud(text)
            print(f"  WOULD: {queue_file.name} ({queue_file.stat().st_size} bytes; {redactions} redactions)")
        return

    seen = existing_slugs(graph_dir)
    created: list[tuple[str, str, str]] = []

    for queue_file in files:
        text = queue_file.read_text(encoding="utf-8", errors="replace")
        sanitized, redactions = sanitize_for_cloud(text)
        print(f"[convert] {queue_file.name} ({len(text)} chars; {redactions} sensitive values redacted)")
        nodes = call_hermes_rlm(_ROOT, queue_file, args.model, sanitized)
        written = 0
        for node in nodes:
            result = write_node(graph_dir, node, queue_file.name, seen)
            if result:
                folder, slug = result
                created.append((folder, slug, queue_file.name))
                written += 1
        print(f"  -> {written} nodes written ({len(nodes)} proposed)")
        if not args.keep_queue_files:
            move_processed(queue_file, queue_dir / "_processed")

    update_index(graph_dir, created)
    blocked = len(queued_files) - len(files)
    if blocked:
        print("\n=== HERMES/RLM HARVEST CONVERSION BLOCKED ===")
        print(f"Processed files: {len(files)}")
        print(f"Held queue files without valid export approval: {blocked}")
        raise SystemExit(2)
    print("\n=== HERMES/RLM HARVEST CONVERSION COMPLETE ===")
    print(f"Processed files: {len(files)}")
    print(f"New nodes: {len(created)}")
    for folder, slug, source in created:
        print(f"  + {folder}/{slug}.md ({source})")


if __name__ == "__main__":
    main()
