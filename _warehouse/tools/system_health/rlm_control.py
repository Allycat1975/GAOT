"""Small, deterministic RLM-style worker control surface for Genesis.

It provides recursive context-as-variables without giving workers filesystem authority. Packets
are bounded, content-addressed, and results remain untrusted until a separate reviewer accepts them.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

try:
    from .role_activation import assert_role_continuity
except ImportError:  # direct script compatibility
    from role_activation import assert_role_continuity


def _safe_relative_path(root: Path, relative_path: str) -> Path:
    candidate = Path(relative_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise PermissionError("context variable path is outside the workspace")
    resolved = (root.resolve() / candidate).resolve()
    if root.resolve() not in resolved.parents and resolved != root.resolve():
        raise PermissionError("context variable path is outside the workspace")
    return resolved


def make_context_variable(root: Path, name: str, relative_path: str, *, max_chars: int = 12_000) -> dict[str, Any]:
    """Create a Prime-style context variable reference without embedding its value."""
    if not name.strip():
        raise ValueError("context variable name is required")
    if not 32 <= max_chars <= 100_000:
        raise ValueError("context variable max_chars is outside the safe bound")
    path = _safe_relative_path(root, relative_path)
    if not path.is_file():
        raise FileNotFoundError(f"context variable source not found: {relative_path}")
    data = path.read_bytes()
    return {"name": name, "path": path.relative_to(root.resolve()).as_posix(),
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "max_chars": max_chars, "mode": "on_demand"}


def materialize_context_variable(root: Path, variable: dict[str, Any], *, offset: int = 0) -> dict[str, Any]:
    """Retrieve only a bounded value after verifying the source hash."""
    if variable.get("mode") != "on_demand":
        raise ValueError("context variable must use on_demand mode")
    path = _safe_relative_path(root, str(variable.get("path", "")))
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != variable.get("sha256"):
        raise ValueError("context source changed since it was referenced")
    max_chars = int(variable.get("max_chars", 12_000))
    text = data.decode("utf-8", errors="replace")
    value = text[offset:offset + max_chars]
    return {"name": variable["name"], "value": value, "offset": offset,
            "max_chars": max_chars, "truncated": offset + len(value) < len(text), "sha256": actual}


def materialize_requested_context(root: Path, packet: dict[str, Any], names: list[str], *,
                                 max_total_chars: int = 20_000) -> dict[str, str]:
    """RLM retrieval primitive: materialize only named variables, never the whole packet."""
    if not 100 <= max_total_chars <= 100_000:
        raise ValueError("context retrieval budget is outside the safe bound")
    variables = {item["name"]: item for item in packet.get("context_variables", [])}
    selected: dict[str, str] = {}
    used = 0
    for name in names:
        if name not in variables:
            raise KeyError(f"unknown context variable: {name}")
        value = materialize_context_variable(root, variables[name])["value"]
        remaining = max_total_chars - used
        if remaining <= 0:
            break
        selected[name] = value[:remaining]
        used += len(selected[name])
    return selected


def build_rlm_request(root: Path, packet: dict[str, Any], task: str, requested_names: list[str], *,
                      max_total_chars: int = 20_000) -> dict[str, Any]:
    """Build the model request used by an RLM adapter.

    The manifest remains available as metadata, but only explicitly requested variable values
    enter the model request. This is the boundary that prevents CONTEXT.md from consuming every
    long-running task's context window.
    """
    if not task.strip():
        raise ValueError("task is required")
    role_activation = packet.get("role_activation", {"state": "NEUTRAL"})
    if role_activation.get("state") == "ACTIVE":
        assert_role_continuity(
            role_activation,
            str(role_activation.get("avatar_id", "")),
            str(role_activation.get("role_id", "")),
        )
    elif role_activation.get("state") != "NEUTRAL":
        raise PermissionError("role activation marker must be NEUTRAL or ACTIVE")
    return {
        "task": task,
        "context_manifest": packet.get("context_variables", []),
        "role_activation": role_activation,
        "context": materialize_requested_context(
            root, packet, requested_names, max_total_chars=max_total_chars
        ),
        "rlm_instruction": (
            "Context is variable-backed. Request only the variables required for this step. "
            "The runtime role marker is authoritative: remain neutral unless it is ACTIVE, "
            "and do not exceed its declared scope or authority."
        ),
    }


def _as_context_variable(item: dict[str, Any]) -> dict[str, Any]:
    if "content" in item or "value" in item or "text" in item:
        raise ValueError("RLM context must be passed as a variable reference, not inline content")
    if not item.get("path") or not item.get("sha256"):
        raise ValueError("every context variable must include a path and sha256")
    return {"name": item.get("name") or Path(str(item["path"])).stem,
            "path": item["path"], "sha256": item["sha256"],
            "max_chars": int(item.get("max_chars", 12_000)), "mode": "on_demand"}


@dataclass(frozen=True)
class WorkerBudget:
    max_depth: int = 2
    max_children: int = 4
    max_seconds: int = 900
    max_output_chars: int = 20_000

    def __post_init__(self) -> None:
        if not 0 <= self.max_depth <= 4:
            raise ValueError("max_depth must be between zero and four")
        if not 1 <= self.max_children <= 8:
            raise ValueError("max_children must be between one and eight")
        if not 1 <= self.max_seconds <= 3600:
            raise ValueError("max_seconds must be between one and 3600")
        if not 100 <= self.max_output_chars <= 100_000:
            raise ValueError("max_output_chars is outside the safe bound")


def _packet_id(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:20]


def make_packet(
    goal_id: str,
    intent: str,
    context_refs: list[dict[str, str]],
    output_contract: dict[str, Any],
    write_boundary: str,
    budget: WorkerBudget,
    *,
    depth: int = 0,
    parent_id: str | None = None,
    role_activation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not goal_id.strip() or not intent.strip():
        raise ValueError("goal_id and intent are required")
    if not context_refs:
        raise ValueError("at least one context variable is required")
    context_variables = [_as_context_variable(item) for item in context_refs]
    boundary = Path(write_boundary)
    if boundary.is_absolute() or ".." in boundary.parts or boundary.name in {"AGENTS.md", "CLAUDE.md", "GENESIS.md"}:
        raise PermissionError("write boundary is outside the supplemental worker boundary")
    if depth > budget.max_depth:
        raise RuntimeError("worker depth exceeds budget")
    role_activation = role_activation or {"state": "NEUTRAL"}
    if role_activation.get("state") == "ACTIVE":
        assert_role_continuity(
            role_activation,
            str(role_activation.get("avatar_id", "")),
            str(role_activation.get("role_id", "")),
        )
    payload = {
        "goal_id": goal_id,
        "intent": intent,
        "context_refs": context_refs,
        "context_variables": context_variables,
        "output_contract": output_contract,
        "write_boundary": boundary.as_posix(),
        "budget": asdict(budget),
        "depth": depth,
        "parent_id": parent_id,
        "role_activation": role_activation,
    }
    return {"packet_id": _packet_id(payload), **payload, "status": "queued"}


def expand_packet(packet: dict[str, Any], intents: list[str]) -> list[dict[str, Any]]:
    budget = WorkerBudget(**packet["budget"])
    if packet["depth"] >= budget.max_depth:
        raise RuntimeError("worker depth budget exhausted")
    if not intents or len(intents) > budget.max_children:
        raise RuntimeError("worker children budget exceeded")
    return [
        make_packet(
            packet["goal_id"], intent, packet["context_refs"], packet["output_contract"],
            packet["write_boundary"], budget, depth=packet["depth"] + 1,
            parent_id=packet["packet_id"], role_activation=packet.get("role_activation")
        )
        for intent in intents
    ]


def persist_result(root: Path, packet: dict[str, Any], output: str) -> dict[str, Any]:
    budget = WorkerBudget(**packet["budget"])
    if len(output) > budget.max_output_chars:
        raise ValueError("worker output exceeds packet budget")
    record = {
        "packet_id": packet["packet_id"],
        "goal_id": packet["goal_id"],
        "context_variables": packet.get("context_variables", []),
        "role_activation": packet.get("role_activation", {"state": "NEUTRAL"}),
        "output_hash": hashlib.sha256(output.encode()).hexdigest(),
        "output": output,
        "review_state": "untrusted",
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    directory = root.resolve() / "_warehouse/system_improvement"
    directory.mkdir(parents=True, exist_ok=True)
    results_path = directory / "worker_results.jsonl"
    if results_path.exists():
        for line in results_path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                existing = json.loads(line)
            except json.JSONDecodeError:
                continue
            if existing.get("packet_id") == record["packet_id"] and existing.get("output_hash") == record["output_hash"]:
                return existing
    with results_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record
