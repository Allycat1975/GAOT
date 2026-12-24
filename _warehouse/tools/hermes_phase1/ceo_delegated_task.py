#!/usr/bin/env python3
"""
CEO-delegated Hermes worker runner.

Execution model:
1. ceo_genesis_holdings frames the delegation via a bounded packet.
2. Hermes Genesis Engineer performs the worker task on the provider model selected through
   HERMES_MODEL. DeepSeek V4.1 Flash (`deepseek-v4.1-flash`) is the default when none is selected.
3. ceo_genesis_holdings reviews the worker output for evidence, drift, and portfolio alignment.
4. The combined worker + CEO-review artifact is written and harvested.

Secret handling: OLLAMA_API_KEY is read from the environment only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import hermes_overwatch
import hermes_run

GH_ROOT = Path(r"C:\Users\Laurien\Downloads\genesis_holdings")
HERE = Path(__file__).resolve().parent
WORKER_PROMPT = HERE / "hermes_system_prompt.md"
CEO_AVATAR = GH_ROOT / "_warehouse" / "avatars" / "ceo_genesis_holdings.md"
HARVEST_DIR = GH_ROOT / "_warehouse" / "knowledge" / "conversation_graph" / "harvest_queue"
if str(GH_ROOT) not in sys.path:
    sys.path.insert(0, str(GH_ROOT))
from _warehouse.tools.system_health.beads_session_store import append_message, close_session, create_session
from _warehouse.tools.system_health.rlm_adapter import run_bounded_material
from _warehouse.tools.system_health.role_activation import activate_role


def ceo_review_prompt() -> str:
    avatar = CEO_AVATAR.read_text(encoding="utf-8", errors="replace")
    return f"""{avatar}

You are acting as the CEO Genesis Holdings review layer, not as the worker.

Your job is to review the worker output and decide whether it is operationally usable.
You must check:
- evidence discipline: are claims tied to provided artifacts?
- drift: does the output contradict current graph/briefing/inventory state?
- authority: does it avoid making Guardian-only decisions?
- next action quality: are recommendations routed to the right owner with done criteria?

Return a compact CEO REVIEW with:
1. Verdict: ACCEPT / ACCEPT WITH CONDITIONS / REVISE / ESCALATE
2. What the worker got right
3. Drift or evidence gaps
4. CEO-approved next actions
5. Anything that must go back to the Guardian
"""


def write_harvest(
    session_id: str,
    title: str,
    out_path: Path,
    worker: str,
    worker_model: str,
    review: str,
    review_model: str,
    overwatch: str,
) -> Path:
    HARVEST_DIR.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d")
    path = HARVEST_DIR / f"CEO_DELEGATED_{date}_{session_id[:8]}.md"
    content = f"""# CEO-DELEGATED HERMES HARVEST HANDOFF

- mwp_stage: Stage 02 Execute + CEO Review
- session_id: {session_id}
- orchestrator: ceo_genesis_holdings
- worker: Hermes Genesis Engineer
- backend_model: {worker_model}
- review_backend_model: {review_model}
- task_summary: {title}
- files_changed: {out_path}
- review_status: see CEO REVIEW below

## Worker output

{worker}

## CEO review

{review}

## Overwatch scan

{overwatch}
"""
    path.write_text(content, encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--title", required=True)
    parser.add_argument("--packet", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--rlm-variable", action="append", default=[],
                        help="Named context variable to materialize from a JSON RLM packet")
    parser.add_argument("--allow-legacy-inline-packet", action="store_true",
                        help="Explicit compatibility escape hatch; not permitted for long-running RLM work")
    args = parser.parse_args()

    packet_path = Path(args.packet)
    if not packet_path.is_absolute():
        packet_path = GH_ROOT / packet_path
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = GH_ROOT / out_path

    packet = packet_path.read_text(encoding="utf-8", errors="replace")
    worker_system = WORKER_PROMPT.read_text(encoding="utf-8", errors="replace")
    packet_data = json.loads(packet) if packet_path.suffix.lower() == ".json" else None
    if packet_data and packet_data.get("context_variables"):
        if not args.rlm_variable:
            parser.error("JSON RLM packets require at least one --rlm-variable")
        worker_task = (
            "Execute the CEO packet as the delegated worker using only the explicitly selected RLM "
            "variables. Produce the worker deliverable only and do not review yourself as CEO."
        )
    else:
        if not args.allow_legacy_inline_packet:
            parser.error(
                "long-running delegated work requires a JSON RLM packet; "
                "use --allow-legacy-inline-packet only for an explicitly bounded compatibility run"
            )
        worker_task = (
            "You are the delegated Hermes Genesis Engineer worker. Do the work in this CEO packet. "
            "Do not review yourself as CEO. Produce the worker deliverable only.\n\n"
            f"{packet}"
        )

    session_id = str(uuid.uuid4())
    worker_marker = activate_role(
        session_id=session_id,
        avatar_id="hermes_genesis_engineer",
        role_id="hermes_genesis_engineer",
        owner="ceo_genesis_holdings",
        scope="CEO-delegated worker execution",
        authority="bounded-worker-output-only",
        package_hash=hashlib.sha256(WORKER_PROMPT.read_bytes()).hexdigest(),
    )
    worker_session = create_session(
        GH_ROOT, session_id, f"delegated-worker:{args.title}", "ceo_genesis_holdings",
        max_message_chars=100_000, role_activation=worker_marker,
    )
    packet_receipt = f"packet_path={packet_path}; packet_sha256={hashlib.sha256(packet.encode()).hexdigest()}"
    append_message(GH_ROOT, session_id, "operator", packet_receipt, role_activation=worker_marker)
    if packet_data and packet_data.get("context_variables"):
        worker_output, worker_model = hermes_run.run_hermes_rlm(
            worker_system + "\n\n" + worker_task, GH_ROOT, packet_data, args.rlm_variable, max_tokens=8_000)
    else:
        worker_output, worker_model = hermes_run.run_hermes(worker_task, max_tokens=8_000)
    review_session_id = f"{session_id}-review"
    append_message(GH_ROOT, session_id, "worker", worker_output, role_activation=worker_marker)
    append_message(
        GH_ROOT,
        session_id,
        "system",
        json.dumps({
            "event": "delegated_worker_output_ready",
            "model": worker_model,
            "review_session_id": review_session_id,
            "canonical_session_layer": "beads",
        }, sort_keys=True),
        role_activation=worker_marker,
    )
    close_session(GH_ROOT, session_id, "completed")
    review_marker = activate_role(
        session_id=review_session_id,
        avatar_id="ceo_genesis_holdings",
        role_id="ceo_genesis_holdings_role",
        owner="guardian",
        scope="CEO-delegated worker review",
        authority="review-and-escalate-only",
        package_hash=hashlib.sha256(CEO_AVATAR.read_bytes()).hexdigest(),
    )
    review_task = ceo_review_prompt() + """

The CEO packet and worker output are supplied together as the explicit `CONTEXT` variable.
Review only that variable. Return the compact CEO REVIEW requested above and do not perform any
external action.
"""
    review_material = f"""## CEO packet

{packet}

## Worker output

{worker_output}
"""
    review_output, review_model, _review_packet = run_bounded_material(
        GH_ROOT,
        task=review_task,
        material=review_material,
        variable_name="CONTEXT",
        goal_id=f"delegated-review:{args.title}",
        intent=f"Review delegated worker output for {args.title}",
        write_boundary="_warehouse/knowledge/conversation_graph/harvest_queue",
        role_activation=review_marker,
        session_id=review_session_id,
        source_label="delegated-review",
        max_chars=80_000,
        max_tokens=8_000,
    )
    scan = hermes_overwatch.overwatch_scan(worker_output + "\n\n" + review_output)
    overwatch = hermes_overwatch.format_report(scan)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        f"# {args.title}\n\n"
        f"*CEO-orchestrated Hermes worker run - {datetime.now().strftime('%Y-%m-%d')} - session {session_id[:8]}*\n\n"
        "## Worker Output\n\n"
        f"{worker_output}\n\n"
        "## CEO Review\n\n"
        f"{review_output}\n\n"
        "---\n\n"
        f"{overwatch}\n",
        encoding="utf-8",
    )
    handoff = write_harvest(
        session_id, args.title, out_path, worker_output, worker_model,
        review_output, review_model, overwatch,
    )

    print(f"--- CEO delegated run ({worker_model}) ---")
    print(f"session: {session_id}")
    print(f"durable Bead session: {worker_session['bead_path']}")
    print(f"review session: {review_session_id}")
    print(f"deliverable: {out_path}")
    print(f"handoff: {handoff}")
    print("canonical Beads events: worker output, bounded review, and session closure")
    print("")
    print(review_output)


if __name__ == "__main__":
    main()
