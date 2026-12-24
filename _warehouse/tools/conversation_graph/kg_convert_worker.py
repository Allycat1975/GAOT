#!/usr/bin/env python3
"""
KG Convert Worker — commissions DeepSeek to convert harvest queue files to KG nodes.

Two input types:
  (A) GENESIS_MYCELIUM_WU-*.md  — extracts Accepted Memory Records section
  (B) QUEUE_*.md                 — extracts [GUARDIAN]-attributed signal turns

Output: YAML-frontmatter markdown files written to pending_nodes/ for CEO review.
Uses the canonical Hermes/RLM bridge with Beads evidence — never an
unbounded inline model call or ceo_delegated_task.py.

Role: DeepSeek writes, CEO reviews. This script is the plan + dispatch layer only.
"""

import os
import re
import sys
import pathlib
import textwrap
import datetime
import hashlib
import json
import uuid

# ── paths ──────────────────────────────────────────────────────────────────────
_HERE = pathlib.Path(__file__).resolve().parent
_REPO = _HERE.parent.parent.parent
_KG   = _REPO / "_warehouse" / "knowledge" / "conversation_graph"
_QUEUE = _KG / "harvest_queue"
_PENDING = _QUEUE / "pending_nodes"
sys.path.insert(0, str(_REPO))
from _warehouse.tools.hermes_phase1 import hermes_run  # noqa: E402
from _warehouse.tools.system_health.beads_session_store import (  # noqa: E402
    append_message,
    close_session,
    create_session,
)
from _warehouse.tools.system_health.rlm_control import WorkerBudget, make_context_variable, make_packet  # noqa: E402
from _warehouse.tools.system_health.role_activation import activate_role  # noqa: E402

_PENDING.mkdir(exist_ok=True)

# ── KG node schema (embedded so DeepSeek always has it) ────────────────────────
_NODE_SCHEMA = """
## GENESIS KG NODE SCHEMA

Output format — YAML frontmatter then markdown body. No extra commentary, just the file content.

```
---
name: kebab-slug-unique-descriptive
type: decision | context | insight | method | lesson
tags: [tag1, tag2, tag3]
relevance: [ceo-genesis-holdings, relevant-avatar-slugs]
strength: 1-10
date: YYYY-MM-DD
source-session: uuid-or-WU-id
workspace: genesis_holdings | agora | lex | temenos | aria_sino | ip_access
status: active | resolved | pending-approval | foundational
related: [[related-node-slug]]
---

# TYPE: Title

## Body
Clear, factual, structured. No padding.
```

Type mapping from memory record types:
  episodic  → lesson   (what happened, what was accepted, what failed)
  semantic  → context  (factual knowledge about how a component works)
  procedural → method  (how to do a process or enforce a boundary)
  working   → context  (current state / next actions)

Strength: 10=foundational, 8-9=high, 6-7=useful, 4-5=specific. Accepted WU outputs = 8-9.

IMPORTANT: output ONLY the markdown for the node file. No preamble, no "Here is the node:".
Separate multiple nodes with exactly this delimiter on its own line:
  ===NODE_BOUNDARY===
"""

_SYSTEM_PROMPT = """You are a knowledge graph node writer for the Genesis Holdings conversation
knowledge graph. You convert structured memory records and Guardian conversation signals into
queryable knowledge nodes. You write precise, factual nodes — no padding, no speculation.
You follow the schema exactly. Each node gets its own YAML frontmatter block."""


# ── helper: extract WU memory records ─────────────────────────────────────────
def extract_wu_records(wu_path: pathlib.Path) -> list[str]:
    """Extract bullet records from '## Accepted Memory Records' section."""
    text = wu_path.read_text(encoding="utf-8", errors="replace")
    idx = text.find("## Accepted Memory Records")
    if idx < 0:
        return []
    section = text[idx + len("## Accepted Memory Records"):].strip()
    # Each record is a bullet: "- **type / title:** content (confidence x.xx)"
    records = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("- **"):
            records.append(stripped[2:].strip())  # strip leading "- "
    return records


# ── helper: extract Guardian turns from QUEUE ──────────────────────────────────
def extract_guardian_turns(queue_path: pathlib.Path) -> list[str]:
    """Extract [GUARDIAN] attributed signal lines (skip morning briefing header noise)."""
    lines = queue_path.read_text(encoding="utf-8", errors="replace").splitlines()
    turns = []
    current_turn = None
    NOISE_PATTERNS = [
        "Daily Morning Briefing",
        "headless prompt",
        "You are running unattended",
        "do not spawn subagents",
    ]
    for i, line in enumerate(lines):
        if re.match(r"\*\*\[GUARDIAN\]", line):
            # check if next non-empty line is noise
            content_start = i + 1
            while content_start < len(lines) and not lines[content_start].strip():
                content_start += 1
            if content_start < len(lines):
                next_content = lines[content_start]
                if any(p in next_content for p in NOISE_PATTERNS):
                    current_turn = None
                    continue
            current_turn = line
            turns.append(line)
        elif current_turn and line.strip() and not re.match(r"\*\*\[CLAUDE\]", line):
            # continuation of guardian turn (first content line only)
            turns[-1] = turns[-1] + " " + line.strip()[:300]
            current_turn = None
        elif re.match(r"\*\*\[CLAUDE\]|^##|^---", line):
            current_turn = None
    return turns


# ── commission: WU batch ────────────────────────────────────────────────────────
def _safe_excerpt(text: str, limit: int = 80_000) -> str:
    text = re.sub(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
                  "[REDACTED PRIVATE KEY]", text, flags=re.S)
    text = re.sub(r"(?im)\b(api[_ -]?key|token|password|secret)\s*[:=]\s*[^\s,;]+",
                  r"\1=[REDACTED]", text)
    return text[:limit]


def _hermes_rlm_batch(task: str, material: str, source_label: str, batch_id: str) -> str:
    """Run one bounded KG proposal batch with explicit variable retrieval and Beads evidence."""
    input_dir = _REPO / "_warehouse/system_improvement/.rlm_kg_inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    variable_path = input_dir / f"{batch_id}-{uuid.uuid4().hex}.txt"
    variable_path.write_text(_safe_excerpt(material), encoding="utf-8")
    session_id = str(uuid.uuid4())
    prompt_path = pathlib.Path(hermes_run._PROMPT_PATH)
    role_marker = activate_role(
        session_id=session_id, avatar_id="hermes_genesis_engineer", role_id="hermes_genesis_engineer",
        owner="ceo_genesis_holdings", scope="kg-pending-node-proposals",
        authority="bounded pending-node proposals only", package_hash=hashlib.sha256(prompt_path.read_bytes()).hexdigest(),
    )
    create_session(_REPO, session_id, f"kg-convert:{source_label}", "ceo_genesis_holdings",
                   max_messages=20, max_message_chars=100_000, role_activation=role_marker)
    append_message(_REPO, session_id, "operator", f"Convert {source_label} ({batch_id})", role_activation=role_marker)
    try:
        variable = make_context_variable(
            _REPO, "kg_material", variable_path.relative_to(_REPO).as_posix(), max_chars=80_000)
        packet = make_packet(
            goal_id="kg-pending-node-conversion", intent=f"Create reviewable KG proposals from {source_label}",
            context_refs=[variable],
            output_contract={"format": "kg-node-blocks", "approval": "required-before-promotion"},
            write_boundary="_warehouse/knowledge/conversation_graph/harvest_queue/pending_nodes",
            budget=WorkerBudget(max_depth=1, max_children=1, max_seconds=600, max_output_chars=20_000),
            role_activation=role_marker,
        )
        output, _model = hermes_run.run_hermes_rlm(task, _REPO, packet, ["kg_material"], max_tokens=8_000)
        append_message(_REPO, session_id, "worker", output[:18_000], packet_id=packet["packet_id"],
                       role_activation=role_marker)
        close_session(_REPO, session_id, "completed")
        return output
    except Exception as exc:
        append_message(_REPO, session_id, "system", json.dumps({"status": "failed", "error": str(exc)[:2_000]}),
                       role_activation=role_marker)
        close_session(_REPO, session_id, "failed")
        raise


def commission_wu_batch(wu_paths: list[pathlib.Path], batch_id: str) -> str:
    """Send a batch of WU memory records to DeepSeek. Returns raw output."""
    all_records = []
    for wu in wu_paths:
        wu_id = wu.stem.replace("GENESIS_MYCELIUM_", "")
        records = extract_wu_records(wu)
        for rec in records:
            all_records.append(f"[Source: {wu_id}]\n{rec}")

    if not all_records:
        return ""

    print(f"  [WU batch {batch_id}] {len(all_records)} records → DeepSeek...", flush=True)
    records_text = "\n\n".join(all_records)
    task = f"""{_SYSTEM_PROMPT}

{_NODE_SCHEMA}

## TASK
Convert each of the {len(all_records)} accepted memory records in the selected `kg_material`
variable into one reviewable KG node file. Separate nodes with ===NODE_BOUNDARY===.
Use only the selected variable; do not invent records or claim approval.
"""
    return _hermes_rlm_batch(task, records_text,
                             "Mycelium accepted memory records", batch_id)


# ── commission: QUEUE batch ────────────────────────────────────────────────────
def commission_queue_batch(queue_paths: list[pathlib.Path], batch_id: str) -> str:
    """Send Guardian turns from QUEUE files to DeepSeek. Returns raw output."""
    all_turns = []
    for qp in queue_paths:
        turns = extract_guardian_turns(qp)
        if turns:
            all_turns.append(f"[File: {qp.stem}]\n" + "\n".join(turns[:40]))  # cap per file

    if not all_turns:
        return ""

    combined = "\n\n---\n\n".join(all_turns)
    print(f"  [QUEUE batch {batch_id}] {len(all_turns)} files → DeepSeek...", flush=True)
    task = f"""{_SYSTEM_PROMPT}

{_NODE_SCHEMA}

## TASK
From the Guardian turns in the selected `kg_material` variable, identify the most important
decisions, context facts, insights, methods, or lessons. Write one node for each, skip routine
status and unanswered questions, and separate nodes with ===NODE_BOUNDARY===.
Use only the selected variable; do not invent facts or claim approval.
"""
    return _hermes_rlm_batch(task, combined,
                             "Guardian queue signals", batch_id)


# ── save nodes ─────────────────────────────────────────────────────────────────
def save_nodes(raw_output: str, prefix: str) -> list[pathlib.Path]:
    """Split raw DeepSeek output on ===NODE_BOUNDARY=== and save each node."""
    if not raw_output.strip():
        print("  [WARN] empty output from DeepSeek", flush=True)
        return []

    parts = re.split(r"===NODE_BOUNDARY===", raw_output)
    saved = []
    for i, part in enumerate(parts):
        part = part.strip()
        if not part or "---" not in part:
            continue
        # Extract name from frontmatter
        m = re.search(r"^name:\s*(.+)$", part, re.MULTILINE)
        slug = m.group(1).strip() if m else f"{prefix}-{i:02d}"
        slug = re.sub(r"[^a-z0-9\-]", "-", slug.lower())[:80]
        out_path = _PENDING / f"{slug}.md"
        # Avoid overwrite
        if out_path.exists():
            out_path = _PENDING / f"{slug}-{prefix}-{i:02d}.md"
        out_path.write_text(part, encoding="utf-8")
        saved.append(out_path)
        print(f"    ✓ {out_path.name}", flush=True)
    return saved


# ── mark processed ─────────────────────────────────────────────────────────────
def mark_processed(paths: list[pathlib.Path]):
    """Move source files to _processed/ subfolder."""
    processed_dir = _QUEUE / "_processed"
    processed_dir.mkdir(exist_ok=True)
    for p in paths:
        dest = processed_dir / p.name
        if not dest.exists():
            p.rename(dest)
        else:
            # Keep the source evidence. A collision means the durable processed
            # copy already exists; deleting the queue file would destroy audit
            # evidence and violate append-only retention.
            print(f"  [KEEP] processed copy exists; source retained: {p.name}", flush=True)


# ── main ───────────────────────────────────────────────────────────────────────
def main():
    print("=== KG CONVERT WORKER ===", flush=True)
    print(f"Pending nodes dir: {_PENDING}", flush=True)

    wu_files = sorted(_QUEUE.glob("GENESIS_MYCELIUM_WU-*.md"))
    queue_files = sorted(_QUEUE.glob("QUEUE_*.md"))
    ceo_files = sorted(_QUEUE.glob("CEO_DELEGATED_*.md"))

    print(f"\nInputs: {len(wu_files)} WU files, {len(queue_files)} QUEUE files, "
          f"{len(ceo_files)} CEO-delegated files", flush=True)

    all_source = []
    total_nodes = 0

    # ── A: Mycelium WU files (batch in groups of 5) ───────────────────────────
    if wu_files:
        print(f"\n[A] Processing {len(wu_files)} WU files in batches of 5...", flush=True)
        BATCH = 5
        for i in range(0, len(wu_files), BATCH):
            batch = wu_files[i:i + BATCH]
            batch_id = f"wu-{i // BATCH + 1:02d}"
            try:
                raw = commission_wu_batch(batch, batch_id)
                nodes = save_nodes(raw, batch_id)
                total_nodes += len(nodes)
                all_source.extend(batch)
            except Exception as exc:
                print(f"  [ERROR] batch {batch_id}: {exc}", flush=True)

    # ── B: QUEUE files (batch in groups of 4) ────────────────────────────────
    all_queue = queue_files + ceo_files
    if all_queue:
        print(f"\n[B] Processing {len(all_queue)} QUEUE files in batches of 4...", flush=True)
        BATCH = 4
        for i in range(0, len(all_queue), BATCH):
            batch = all_queue[i:i + BATCH]
            batch_id = f"queue-{i // BATCH + 1:02d}"
            try:
                raw = commission_queue_batch(batch, batch_id)
                nodes = save_nodes(raw, batch_id)
                total_nodes += len(nodes)
                all_source.extend(batch)
            except Exception as exc:
                print(f"  [ERROR] batch {batch_id}: {exc}", flush=True)

    print(f"\n=== COMPLETE: {total_nodes} nodes written to {_PENDING} ===", flush=True)
    print(f"CEO: review {_PENDING} before accepting nodes to main KG folders.", flush=True)
    print("After review: run kg_accept_nodes.py to promote pending → context/decisions/etc.", flush=True)

    if total_nodes > 0:
        mark_processed(all_source)
        print(f"Source files moved to _processed/", flush=True)


if __name__ == "__main__":
    main()
