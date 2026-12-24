#!/usr/bin/env python3
"""Extract durable marketing principles through bounded Hermes/RLM variables.

The former implementation sent 90,000-character transcript chunks directly to an Anthropic API.
This entry point keeps the output format compatible while making each transcript a hash-bound,
on-demand RLM variable and retaining the run in Beads.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _warehouse.tools.hermes_phase1 import hermes_run  # noqa: E402
from _warehouse.tools.system_health.beads_session_store import (  # noqa: E402
    append_message,
    close_session,
    create_session,
)
from _warehouse.tools.system_health.rlm_control import WorkerBudget, make_context_variable, make_packet  # noqa: E402
from _warehouse.tools.system_health.role_activation import activate_role  # noqa: E402

PROMPT = """You are distilling a transcript into durable, ACTIONABLE principles for a
brand/marketing/design knowledge base. The video title is: \"{title}\".

Extract only genuinely useful, transferable principles and tactics for building a brand, writing
conversion copy, designing identity, or running go-to-market. Skip filler, self-promotion,
anecdotes with no lesson, and platform trivia. Prefer 4-10 sharp principles over weak generalities.

Return delimited blocks in EXACTLY this format (no JSON, no prose outside blocks):

@@@PRINCIPLE
title: short imperative name of the principle
category: positioning|copywriting|brand-identity|logo-design|content-strategy|growth|pricing|ai-marketing|other
principle: 2-4 sentences, specific and usable, one paragraph on one line
apply_to_souk: one sentence on how this applies to SOUK or a Genesis brand; otherwise: general
@@@END

If nothing is worth keeping, return exactly: NONE

Use only the explicitly selected RLM variables. Do not claim to have read any other file.
"""


def parse_blocks(text: str, source: str) -> list[dict]:
    out = []
    for block in re.split(r"@@@PRINCIPLE", text):
        block = block.split("@@@END")[0].strip()
        if not block or ":" not in block:
            continue
        item = {"source": source}
        current = None
        for line in block.splitlines():
            key = line.split(":", 1)[0].strip().lower() if ":" in line else ""
            if key in {"title", "category", "principle", "apply_to_souk"}:
                current = key
                item[current] = line.split(":", 1)[1].strip()
            elif current:
                item[current] += " " + line.strip()
        if item.get("title") and item.get("principle"):
            out.append(item)
    return out


def _session_id(title: str) -> str:
    return "principles-" + uuid.uuid4().hex[:40]


def extract_one(transcript: Path, title: str, model: str | None = None) -> list[dict]:
    raw = transcript.read_text(encoding="utf-8", errors="replace")
    input_dir = ROOT / "_warehouse/system_improvement/.rlm_extract_inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    variable_path = input_dir / f"{hashlib.sha256(raw.encode()).hexdigest()[:24]}.txt"
    variable_path.write_text(raw, encoding="utf-8")
    session_id = _session_id(title)
    marker = activate_role(
        session_id=session_id, avatar_id="knowledge_harvester", role_id="knowledge_harvester",
        owner="guardian", scope="marketing-principles-extraction", authority="propose knowledge only",
        package_hash=hashlib.sha256(PROMPT.encode()).hexdigest(),
    )
    create_session(ROOT, session_id, "marketing-principles-extraction", "guardian", role_activation=marker)
    append_message(ROOT, session_id, "operator", f"Extract principles from {transcript}", role_activation=marker)
    try:
        if model:
            hermes_run.MODEL = model
        relative = variable_path.relative_to(ROOT).as_posix()
        refs = [make_context_variable(ROOT, "transcript", relative, max_chars=80_000)]
        packet = make_packet(
            goal_id="marketing-principles-extraction", intent=f"Extract principles from {title}",
            context_refs=refs,
            output_contract={"format": "delimited-principle-blocks", "writes": []},
            write_boundary="_warehouse/knowledge/creative_director/synthesis",
            budget=WorkerBudget(max_depth=1, max_children=1, max_seconds=900, max_output_chars=30_000),
            role_activation=marker,
        )
        task = PROMPT.format(title=title) + "\nReturn the blocks only."
        output, _model_name = hermes_run.run_hermes_rlm(task, ROOT, packet, ["transcript"], max_tokens=4_096)
        append_message(ROOT, session_id, "worker", output[:18_000], packet_id=packet["packet_id"], role_activation=marker)
        close_session(ROOT, session_id, "completed")
        return parse_blocks(output, title)
    except Exception as exc:
        append_message(ROOT, session_id, "system", json.dumps({"status": "failed", "error": str(exc)[:2_000]}),
                       role_activation=marker)
        close_session(ROOT, session_id, "failed")
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--transcripts-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--model", default=os.environ.get("HERMES_MODEL", hermes_run.MODEL))
    args = parser.parse_args()
    transcripts = sorted(Path(args.transcripts_dir).glob("*.txt"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# MARKETING & BRAND PRINCIPLES — bounded Hermes/RLM extraction\n"
        "## Auto-extracted; review before folding into canonical strategy.\n", encoding="utf-8")
    total = 0
    for transcript in transcripts:
        title = transcript.stem
        print(f"[extract] {title[:60]}...")
        principles = extract_one(transcript, title, args.model)
        with out.open("a", encoding="utf-8") as handle:
            handle.write(f"\n\n## {title[:80]}\n")
            for item in principles:
                handle.write(f"\n### {item.get('title')}  `[{item.get('category', 'other')}]`\n")
                handle.write(item.get("principle", "") + "\n")
                applied = item.get("apply_to_souk", "").strip()
                if applied and applied.lower() != "general":
                    handle.write(f"**→ SOUK:** {applied}\n")
        total += len(principles)
    print(f"\n=== {total} principles written to {args.out} ===")


if __name__ == "__main__":
    main()
