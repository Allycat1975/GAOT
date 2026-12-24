#!/usr/bin/env python3
"""
Hermes harvest hook — run a Hermes task AND capture it into Genesis institutional memory.

This closes the Phase-1 governance requirement (HERMES_PHASE1_PILOT_BUILD_SHEET_2026-07-27.md,
"Exact memory and audit harvest contract"): every Hermes-run task must emit
  (1) one harvest-queue handoff markdown -> feeds the conversation/knowledge graph, and
  (2) one Bead -> the Beads institutional record.
So Hermes never becomes a private memory island: its runtime output flows back into the same
institutional memory as everything else in Genesis.

Usage:
    python hermes_task.py --title "Short task summary" [--stage "Stage 02 Execute"] \
        [--node genesis_holdings] [--level HOLDING] [--out path/to/deliverable.md] "<task text>"
    echo "<task text>" | python hermes_task.py --title "..."

The Ollama API key is read from OLLAMA_API_KEY (never stored in a file). See hermes_run.py.
"""
import os
import re
import sys
import uuid
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import hermes_run  # reuse run_hermes()
import hermes_overwatch  # observe + flag fabricated paths / unsourced figures

_HERE = os.path.dirname(os.path.abspath(__file__))
_GH_ROOT = r"C:\Users\Laurien\Downloads\genesis_holdings"
_HARVEST_DIR = os.path.join(_GH_ROOT, "_warehouse", "knowledge", "conversation_graph", "harvest_queue")
_PROFILE = "genesis-paperclip-pilot"
_AGENT = "Hermes Genesis Engineer"

if _GH_ROOT not in sys.path:
    sys.path.insert(0, _GH_ROOT)
from _warehouse.tools.system_health.beads_session_store import append_message, close_session, create_session
from _warehouse.tools.system_health.rlm_control import WorkerBudget, make_context_variable, make_packet
from _warehouse.tools.system_health.role_activation import activate_role


def _extract_followups(text):
    """Pull a trailing 'Follow-up recommendations' block out of Hermes's output, if present."""
    m = re.search(r"follow[\s\-]*up recommendations?\s*[:\-]*\s*\n(.+)$", text, re.I | re.S)
    return m.group(1).strip() if m else "(none explicitly stated — see full output)"


def _write_harvest_handoff(session_id, stage, title, model, out_path, content, ow_report=""):
    os.makedirs(_HARVEST_DIR, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d")
    fname = f"HERMES_{date}_{session_id[:8]}.md"
    path = os.path.join(_HARVEST_DIR, fname)
    followups = _extract_followups(content)
    handoff = f"""# HERMES HARVEST HANDOFF

- paperclip_issue_id: (none — standalone Hermes cloud-runner path, no Paperclip)
- paperclip_run_id: (none)
- mwp_stage: {stage}
- hermes_session_id: {session_id}
- hermes_profile: {_PROFILE}
- paperclip_agent_name: {_AGENT}
- backend_model: {model}
- task_summary: {title}
- key_decisions: (analytical/decision-support output — distil at Convert stage from the transcript below)
- skills_invoked: (cloud-runner: no external skill tools; persona-guided reasoning)
- files_changed: {out_path or '(none — output returned to caller)'}
- follow_up_recommendations: {followups}

## Transcript summary

Hermes was tasked: {title}

## Decision-relevant excerpts

{content}

## Overwatch scan

{ow_report or '(not run)'}
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(handoff)
    return path


def _record_harvest_event(root, session_id, role_activation, model, handoff_path, out_path):
    """Record the handoff in the already-open canonical hash-chained Beads session."""
    return append_message(
        root,
        session_id,
        "system",
        json.dumps({
            "event": "harvest_handoff_queued",
            "model": model,
            "handoff": handoff_path,
            "deliverable": out_path or None,
            "canonical_session_layer": "beads",
        }, sort_keys=True),
        role_activation=role_activation,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True, help="Short task summary (used in Bead + handoff)")
    ap.add_argument("--stage", default="Stage 02 Execute")
    ap.add_argument("--node", default="genesis_holdings")
    ap.add_argument("--level", default="HOLDING",
                    choices=["MICRO", "PROJECT", "COMPANY", "GROUP", "HOLDING"])
    ap.add_argument("--out", default="", help="Optional path to save the deliverable")
    ap.add_argument("--rlm-packet", default="", help="JSON RLM packet containing context variables")
    ap.add_argument("--context-variable", action="append", default=[],
                    help="Named context variable to materialize; repeat for multiple variables")
    ap.add_argument("--context-file", default="",
                    help="Workspace-relative file to expose as one explicit RLM variable")
    ap.add_argument("--max-tokens", type=int, default=8_000,
                    help="Maximum completion tokens for the governed worker artefact (default: 8000)")
    ap.add_argument("--allow-legacy-inline-task", action="store_true",
                    help="Explicit compatibility escape hatch for a bounded smoke test")
    ap.add_argument("task", nargs="*", help="Task text (or pipe via stdin)")
    args = ap.parse_args()

    task = " ".join(args.task).strip()
    if not task and not sys.stdin.isatty():
        task = sys.stdin.read().strip()
    if not task:
        sys.exit('No task text provided. Usage: python hermes_task.py --title "..." "<task>"')
    if args.max_tokens < 1 or args.max_tokens > 16_000:
        sys.exit("--max-tokens must be between 1 and 16000")

    session_id = str(uuid.uuid4())
    role_activation = activate_role(
        session_id=session_id,
        avatar_id="hermes_genesis_engineer",
        role_id="hermes_genesis_engineer",
        owner="ceo_genesis_holdings",
        scope=args.stage,
        authority="bounded-worker-output-only",
        package_hash=hashlib.sha256(Path(hermes_run._PROMPT_PATH).read_bytes()).hexdigest(),
    )
    session = create_session(
        Path(_GH_ROOT), session_id, f"hermes:{args.title}", "ceo_genesis_holdings",
        role_activation=role_activation,
    )
    append_message(Path(_GH_ROOT), session_id, "operator", task[:18_000], role_activation=role_activation)
    try:
        packet_id = None
        if args.context_file:
            context_path = Path(args.context_file)
            if not context_path.is_absolute():
                context_path = Path(_GH_ROOT) / context_path
            context_path = context_path.resolve()
            root_path = Path(_GH_ROOT).resolve()
            if root_path not in context_path.parents or not context_path.is_file():
                raise RuntimeError("--context-file must name an existing file inside the Genesis workspace")
            variable_name = args.context_variable[0] if args.context_variable else "CONTEXT"
            variable = make_context_variable(
                root_path, variable_name, context_path.relative_to(root_path).as_posix(), max_chars=80_000)
            packet = make_packet(
                goal_id=f"hermes-task-{args.title}", intent=task[:500], context_refs=[variable],
                output_contract={"format": "text", "writes": []}, write_boundary="_warehouse/system_improvement",
                budget=WorkerBudget(max_depth=1, max_children=1, max_seconds=900, max_output_chars=50_000),
                role_activation=role_activation,
            )
            content, model = hermes_run.run_hermes_rlm(
                task, Path(_GH_ROOT), packet, [variable_name], max_tokens=args.max_tokens
            )
            packet_id = packet["packet_id"]
        elif args.rlm_packet:
            packet_path = Path(args.rlm_packet)
            if not packet_path.is_absolute():
                packet_path = Path(_GH_ROOT) / packet_path
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            if not args.context_variable:
                raise RuntimeError("--rlm-packet requires at least one --context-variable")
            content, model = hermes_run.run_hermes_rlm(
                task, _GH_ROOT, packet, args.context_variable, max_tokens=args.max_tokens,
            )
            packet_id = packet.get("packet_id")
        elif args.allow_legacy_inline_task:
            content, model = hermes_run.run_hermes(task, max_tokens=args.max_tokens)
        else:
            raise RuntimeError(
                "long-running Hermes tasks require --rlm-packet or --context-file; "
                "use --allow-legacy-inline-task only for an explicitly bounded smoke test"
            )
    except Exception as e:  # noqa: BLE001
        try:
            append_message(Path(_GH_ROOT), session_id, "system", json.dumps({"status": "failed", "error": str(e)[:2_000]}),
                           role_activation=role_activation)
            close_session(Path(_GH_ROOT), session_id, "failed")
        except Exception:
            pass
        sys.exit(f"ERROR: {e}")
    append_message(Path(_GH_ROOT), session_id, "worker", content[:18_000], role_activation=role_activation,
                   packet_id=packet_id)

    # Overwatch: observe + flag BEFORE anything is trusted or saved.
    scan = hermes_overwatch.overwatch_scan(content)
    ow_report = hermes_overwatch.format_report(scan)
    banner = ""
    if hermes_overwatch.has_red(scan):
        banner = ("> ⚠️ **OVERWATCH: this output cites file path(s) that do NOT exist on disk. "
                  "Treat the flagged specifics as fabricated until confirmed. See the Overwatch scan at "
                  "the foot of this file.**\n\n")

    out_path = ""
    if args.out:
        out_path = args.out if os.path.isabs(args.out) else os.path.join(_GH_ROOT, args.out)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(f"# {args.title}\n\n*Hermes Genesis Engineer ({model}) — {datetime.now().strftime('%Y-%m-%d')} — session {session_id[:8]}*\n\n{banner}{content}\n\n---\n\n{ow_report}\n")

    handoff_path = _write_harvest_handoff(session_id, args.stage, args.title, model, out_path, content, ow_report)
    bead_event = _record_harvest_event(
        Path(_GH_ROOT), session_id, role_activation, model, handoff_path, out_path,
    )
    close_session(Path(_GH_ROOT), session_id, "completed")

    print(f"--- Hermes Genesis Engineer ({model}) ---\n{content}\n")
    print(ow_report)
    print("\n=== harvest hook ===")
    print(f"  session:  {session_id}")
    print(f"  durable Bead session: {session['bead_path']}")
    print(f"  handoff:  {handoff_path}")
    print(f"  bead event: {bead_event['message_id']}")
    if out_path:
        print(f"  deliverable: {out_path}")


if __name__ == "__main__":
    main()
