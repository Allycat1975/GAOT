"""Shared bounded Hermes/RLM adapter for standalone Genesis workers.

Long-running entrypoints use this helper instead of passing their full working
material directly as a model prompt. The material is retained as an explicit
hash-bound variable, retrieved only by name, and the execution evidence is
recorded in a canonical Beads session.
"""
from __future__ import annotations

import hashlib
import pathlib
from typing import Any

from _warehouse.tools.hermes_phase1 import hermes_run
from _warehouse.tools.system_health.beads_session_store import (
    append_message,
    close_session,
    create_session,
)
from _warehouse.tools.system_health.rlm_control import WorkerBudget, make_context_variable, make_packet
from _warehouse.tools.system_health.role_activation import assert_role_continuity


def run_bounded_material(
    root: pathlib.Path,
    *,
    task: str,
    material: str,
    variable_name: str = "CONTEXT",
    goal_id: str,
    intent: str,
    write_boundary: str,
    role_activation: dict[str, Any] | None = None,
    session_id: str | None = None,
    source_label: str = "standalone-worker",
    max_chars: int = 80_000,
    max_tokens: int = 8_000,
    max_seconds: int = 900,
) -> tuple[str, str, dict[str, Any]]:
    """Run a bounded RLM task over one explicit on-demand context variable."""
    if not task.strip() or not material.strip():
        raise ValueError("task and material are required")
    if not role_activation or role_activation.get("state") != "ACTIVE":
        raise PermissionError("explicit role activation is required for an RLM worker")
    assert_role_continuity(
        role_activation,
        str(role_activation.get("avatar_id", "")),
        str(role_activation.get("role_id", "")),
    )
    if not 32 <= max_chars <= 100_000:
        raise ValueError("max_chars is outside the safe bound")
    root = root.resolve()
    input_dir = root / "_warehouse" / "system_improvement" / ".rlm_standalone_inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(material.encode("utf-8", "replace")).hexdigest()[:20]
    source_path = input_dir / f"{source_label}-{digest}.txt"
    if not source_path.exists():
        source_path.write_text(material, encoding="utf-8")

    session_id = session_id or str(role_activation["session_id"])
    if role_activation.get("session_id") != session_id:
        raise PermissionError("role activation marker is bound to another session")
    session_owner = str((role_activation or {}).get("owner") or "hermes_genesis_engineer")
    create_session(
        root,
        session_id,
        goal_id,
        session_owner,
        max_messages=20,
        max_message_chars=100_000,
        role_activation=role_activation,
    )
    try:
        variable = make_context_variable(
            root,
            variable_name,
            source_path.relative_to(root).as_posix(),
            max_chars=max_chars,
        )
        packet = make_packet(
            goal_id=goal_id,
            intent=intent,
            context_refs=[variable],
            output_contract={"format": "worker-output", "review": "required"},
            write_boundary=write_boundary,
            budget=WorkerBudget(
                max_depth=1,
                max_children=1,
                max_seconds=max_seconds,
                max_output_chars=100_000,
            ),
            role_activation=role_activation,
        )
        append_message(root, session_id, "operator", task[:18_000], role_activation=role_activation)
        output, model = hermes_run.run_hermes_rlm(
            task, root, packet, [variable_name], max_tokens=max_tokens
        )
        append_message(
            root,
            session_id,
            "worker",
            output[:100_000],
            packet_id=packet["packet_id"],
            role_activation=role_activation,
        )
        close_session(root, session_id, "completed")
        return output, model, packet
    except Exception as exc:
        try:
            append_message(
                root,
                session_id,
                "system",
                f"RLM task failed: {str(exc)[:2_000]}",
                role_activation=role_activation,
            )
            close_session(root, session_id, "failed")
        except Exception:
            pass
        raise
