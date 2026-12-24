#!/usr/bin/env python3
"""Fail-fast health checks for the Genesis control plane.

This is deliberately observational. It never changes queues, graph nodes, role files,
or scheduler state. Its job is to expose a broken link before a scheduled wrapper reports
success merely because a command exited cleanly.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
from datetime import datetime
from pathlib import Path

try:
    from ..hermes_phase1 import hermes_run
    from ..role_harness_audit import build_report as build_role_harness_report
    from .routing_registry import load_registry
    from .scheduler_health import inspect_tasks
    from .self_improvement_loop import inspect_loop
    from .graph_health import inspect_graph
    from .beads_session_store import inspect_sessions
    from .rlm_kernel_audit import audit_rlm_sources
    from ..conversation_graph.harvest_review_server import summarize_reviews
except ImportError:  # direct `python system_preflight.py` execution
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from hermes_phase1 import hermes_run
    from role_harness_audit import build_report as build_role_harness_report
    from routing_registry import load_registry
    from scheduler_health import inspect_tasks
    from self_improvement_loop import inspect_loop
    from graph_health import inspect_graph
    from beads_session_store import inspect_sessions
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conversation_graph"))
    from harvest_review_server import summarize_reviews
    from rlm_kernel_audit import audit_rlm_sources


def _queue_files(root: Path) -> list[Path]:
    queue_dir = root / "_warehouse/knowledge/conversation_graph/harvest_queue"
    if not queue_dir.exists():
        return []
    patterns = ("QUEUE_*.md", "HERMES_*.md", "CEO_DELEGATED_*.md")
    return sorted((path for pattern in patterns for path in queue_dir.glob(pattern)), key=lambda p: p.name)


def _latest_stage05(root: Path) -> Path | None:
    output_dir = root / "ai_workspace/stages/05_self_improvement/output"
    outputs = list(output_dir.glob("*STAGE05*.md")) if output_dir.exists() else []
    return max(outputs, key=lambda p: p.stat().st_mtime, default=None)


def _stage05_log_start_epoch(log: Path) -> float:
    """Read the run start marker; the log also receives post-output registration lines."""
    try:
        first_line = log.read_text(encoding="utf-8", errors="replace").splitlines()[0]
        stamp = first_line[first_line.index("[") + 1:first_line.index("]")]
        return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").timestamp()
    except (OSError, IndexError, ValueError):
        return log.stat().st_mtime


def _latest_recorded_hermes_model(log: Path | None) -> str:
    if not log:
        return hermes_run.MODEL
    try:
        matches = re.findall(r'"model"\s*:\s*"([^"]+)"', log.read_text(encoding="utf-8", errors="replace"))
        return matches[-1] if matches else hermes_run.MODEL
    except OSError:
        return hermes_run.MODEL


def _hermes_backend_check(latest_log: Path | None) -> dict[str, str | bool]:
    """Report Hermes readiness with a bounded local catalogue check only."""
    model = _latest_recorded_hermes_model(latest_log)
    if not hermes_run.KEY and hermes_run._endpoint_requires_key():
        if (
            hermes_run.ENDPOINT == hermes_run.DEFAULT_ENDPOINT
            and hermes_run._local_backend_available()
        ):
            return {
                "status": "configured",
                "model": hermes_run._local_model_name(),
                "reason": "installed local Ollama model is available as the automatic Hermes failover",
            }
        return {
            "status": "missing_credentials",
            "model": model,
            "reason": "OLLAMA_API_KEY or the current-user Credential Manager entry is unavailable",
        }
    if latest_log:
        text = latest_log.read_text(encoding="utf-8", errors="replace").lower()
        network_markers = ("winerror 10013", "socket", "timed out", "connection refused", "name or service not known")
        fallback_markers = ("deterministic_fallback", "deterministic diagnostic fallback", "no model analysis was produced")
        if (
            ("calling hermes backend" in text and any(marker in text for marker in network_markers))
            or any(marker in text for marker in fallback_markers)
        ):
            return {
                "status": "unreachable_last_run",
                "model": model,
                "reason": "the latest recorded Hermes run failed at provider/network access; no network probe was attempted",
            }
    if not hermes_run.KEY and not hermes_run._endpoint_requires_key():
        return {
            "status": "configured",
            "model": model,
            "reason": "explicit loopback Hermes endpoint is configured; no cloud credential is required",
        }
    return {"status": "configured", "model": model, "reason": "credentials are available; network reachability is unprobed"}


def _role_control_check() -> dict[str, object]:
    """Summarise live role certification without treating readiness score as authority."""
    report = build_role_harness_report()
    counts = report.get("licence_state_counts", {})
    non_full = [
        {
            "asset_id": asset["asset_id"],
            "asset_type": asset["asset_type"],
            "licence_state": asset["licence_state"],
            "missing_controls": asset.get("missing_controls", []),
        }
        for asset in report.get("assets", [])
        if asset.get("licence_state") != "FULL"
    ]
    return {
        "status": "healthy" if not non_full else "blocked",
        "asset_count": report.get("asset_count", 0),
        "full": counts.get("FULL", 0),
        "conditional": counts.get("CONDITIONAL", 0),
        "draft": counts.get("DRAFT", 0),
        "blocked": counts.get("BLOCKED", 0),
        "non_full_assets": non_full[:50],
        "top_gaps": report.get("top_gaps", [])[:10],
    }


def _mycelium_runtime_check(root: Path) -> dict[str, str]:
    """Report whether the Mycelium PostgreSQL runtime is configured without starting it."""
    if os.environ.get("DATABASE_URL"):
        return {"status": "configured", "reason": "DATABASE_URL is present in the current process"}
    runtime_dir = root / "_warehouse/tools/genesis_mycelium/.runtime"
    credential = runtime_dir / "temenos_mycelium.dpapi"
    if not credential.is_file():
        return {
            "status": "missing_runtime",
            "reason": "DATABASE_URL is absent and the Temenos runtime credential is not bootstrapped",
        }
    try:
        with socket.create_connection(("127.0.0.1", 55432), timeout=0.25):
            return {
                "status": "configured",
                "reason": "Temenos credential exists and the local PostgreSQL tunnel is reachable",
            }
    except OSError:
        return {
            "status": "tunnel_not_ready",
            "reason": "Temenos credential exists but local port 55432 is not reachable; run run_temenos.ps1 for an explicit Mycelium operation",
        }


def collect_preflight(root: Path) -> dict:
    root = root.resolve()
    checks: dict[str, dict] = {}
    blockers: list[str] = []

    queue_files = _queue_files(root)
    state_file = root / "_warehouse/knowledge/conversation_graph/.harvest_state"
    approval_files = [path for path in queue_files if path.with_suffix(path.suffix + ".export-approved.json").exists()]
    pending_dir = root / "_warehouse/knowledge/conversation_graph/harvest_queue/pending_nodes"
    pending_candidates = len(list(pending_dir.glob("*.md"))) if pending_dir.exists() else 0
    review_ledger = root / "_warehouse/knowledge/conversation_graph/harvest_queue/harvest_review.jsonl"
    try:
        review_summary = summarize_reviews(pending_dir, review_ledger)
    except ValueError as exc:
        review_summary = {"status": "invalid", "reason": str(exc)}
        blockers.append("harvest review ledger is invalid")
    else:
        review_summary = {"status": "healthy" if review_summary["pending"] == 0 else "backlog", **review_summary}
    if queue_files:
        checks["harvest"] = {
            "status": "blocked" if not approval_files else "backlog",
            "queue_files": len(queue_files),
            "export_approved": len(approval_files),
            "pending_candidates": pending_candidates,
            "review": review_summary,
            "last_state": state_file.read_text(encoding="utf-8", errors="replace").strip()
            if state_file.exists() else None,
        }
        if not approval_files:
            blockers.append("harvest queue has files but zero export-approved conversion inputs")
    else:
        checks["harvest"] = {
            "status": "healthy", "queue_files": 0, "export_approved": 0,
            "pending_candidates": pending_candidates, "review": review_summary,
        }

    stage05_log_dir = root / "_warehouse/tools/stage05/logs"
    logs = sorted(stage05_log_dir.glob("stage05_*.log"), key=lambda p: p.stat().st_mtime) if stage05_log_dir.exists() else []
    latest_log = logs[-1] if logs else None
    latest_output = _latest_stage05(root)
    latest_log_text = latest_log.read_text(encoding="utf-8", errors="replace") if latest_log else ""
    failed = bool(latest_log and "FAILED" in latest_log_text)
    deterministic_fallback = "deterministic_fallback" in latest_log_text.lower()
    output_fresh = bool(
        latest_log and latest_output
        and latest_output.stat().st_mtime >= _stage05_log_start_epoch(latest_log)
    )
    checks["stage05"] = {
        "status": "blocked" if failed or deterministic_fallback or (latest_log and not output_fresh) else "healthy",
        "latest_log": latest_log.name if latest_log else None,
        "latest_output": latest_output.name if latest_output else None,
        "output_fresh": output_fresh,
        "mode": "deterministic_fallback" if deterministic_fallback else "hermes_rlm" if latest_log else None,
    }
    if failed:
        blockers.append("latest Stage 05 run failed")
    if deterministic_fallback:
        blockers.append("latest Stage 05 run used a deterministic fallback; Hermes/RLM analysis is unavailable")
    if latest_log and not output_fresh:
        blockers.append("latest Stage 05 run produced no fresh output artifact")

    if (root / "AGENTS.md").exists():
        provider = _hermes_backend_check(latest_log)
        checks["hermes_backend"] = provider
        if provider["status"] == "missing_credentials":
            blockers.append("Hermes backend credentials are unavailable")
        elif provider["status"] == "unreachable_last_run":
            blockers.append("Hermes backend was unreachable in the latest recorded run")
    else:
        checks["hermes_backend"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        role_control = _role_control_check()
        checks["role_control"] = role_control
        if role_control["status"] != "healthy":
            blockers.append("role harness certification has non-FULL assets")
    else:
        checks["role_control"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        mycelium = _mycelium_runtime_check(root)
        checks["mycelium_runtime"] = mycelium
        if mycelium["status"] != "configured":
            blockers.append("Genesis Mycelium database runtime is not ready")
    else:
        checks["mycelium_runtime"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    chrome_manifest = root / "_warehouse/tools/browser_capture_bridge/chrome_extension/manifest.json"
    chrome_ok = chrome_manifest.exists()
    checks["chrome_extension"] = {"status": "healthy" if chrome_ok else "missing", "manifest": str(chrome_manifest)}
    if not chrome_ok:
        blockers.append("Chrome capture extension is missing")

    if (root / "AGENTS.md").exists():
        try:
            registry = load_registry(root)
            checks["routing_registry"] = {
                "status": "healthy",
                "version": registry["version"],
                "routes": len(registry["routes"]),
            }
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            checks["routing_registry"] = {"status": "invalid", "reason": str(exc)}
            blockers.append("owner routing registry is missing or invalid")
    else:
        checks["routing_registry"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        scheduler = inspect_tasks(root)
        checks["scheduler"] = scheduler
        if scheduler["status"] != "healthy":
            if scheduler.get("unavailable"):
                blockers.append("Windows Task Scheduler could not be queried; required tasks are unverified")
            else:
                blockers.append("required Genesis scheduled tasks are missing, disabled, or mismatched")
    else:
        checks["scheduler"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        improvement = inspect_loop(root)
        checks["self_improvement"] = improvement
        if improvement["status"] == "blocked":
            if "canonical Beads" in str(improvement.get("reason", "")):
                blockers.append("canonical self-improvement Beads projection is corrupt or unreadable")
            else:
                blockers.append("persistent self-improvement goal loop is missing or stalled")
        elif improvement["status"] == "attention":
            blockers.append("self-improvement proposals are awaiting review")
    else:
        checks["self_improvement"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        sessions = inspect_sessions(root)
        checks["rlm_sessions"] = sessions
        if sessions["status"] != "healthy":
            blockers.append("retained RLM session state is corrupt or unreadable")
    else:
        checks["rlm_sessions"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        rlm_kernel = audit_rlm_sources(root)
        checks["rlm_kernel"] = rlm_kernel
        if rlm_kernel["status"] != "healthy":
            blockers.append("active RLM adapter contract is missing or bypassed")
    else:
        checks["rlm_kernel"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    if (root / "AGENTS.md").exists():
        graph = inspect_graph(root)
        graph = {
            **graph,
            "unindexed_count": len(graph.get("unindexed", [])),
            "via_subindex_count": len(graph.get("via_subindex", [])),
            "broken_links_count": len(graph.get("broken_links", [])),
            "unindexed_sample": graph.get("unindexed", [])[:20],
        }
        graph.pop("unindexed", None)
        graph.pop("via_subindex", None)
        graph.pop("broken_links", None)
        checks["conversation_graph"] = graph
        if graph["status"] != "healthy":
            blockers.append("conversation graph index is out of sync with node files")
    else:
        checks["conversation_graph"] = {"status": "not_checked", "reason": "fixture or non-Genesis root"}

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(root),
        "status": "blocked" if blockers else "healthy",
        "blockers": blockers,
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Genesis control-plane health")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[3], type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = collect_preflight(args.root)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Genesis preflight: {report['status'].upper()}")
        for blocker in report["blockers"]:
            print(f"BLOCKER: {blocker}")
    return 1 if report["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
