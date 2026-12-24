"""Durable, review-gated control plane for continual system improvement.

This is intentionally model-agnostic. Stage 05 and workers create proposals; a human reviewer
approves them; only the small supplemental namespace can be changed by this transaction. The
base governance and role files remain outside the refinement surface.
"""
from __future__ import annotations

import hashlib
import json
import argparse
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .beads_session_store import append_message, close_session, create_session, iter_sessions, resume_session
except ImportError:  # direct script compatibility
    from beads_session_store import append_message, close_session, create_session, iter_sessions, resume_session


_PROPOSAL_RE = re.compile(r"^###\s+(P\d+)\s+(?:—|-)\s+(.+?)\s*$", re.MULTILINE)
_IMMUTABLE_NAMES = {"AGENTS.md", "CLAUDE.md", "GENESIS.md", "CONTEXT.md"}


class CanonicalBeadsError(RuntimeError):
    """Raised when the durable self-improvement event projection cannot be trusted."""


def _semantic_proposal_key(title: str, body: str) -> str:
    """Return a conservative identity for recurring operational findings.

    Model wording and P-number assignments vary between passes. These fingerprints only merge
    known, unambiguous control-plane domains; unknown proposals continue to use exact-content
    identity and are never guessed into an existing review item.
    """
    haystack = f"{title}\n{body}".lower()
    domains = (
        ("scheduler-state", ("task scheduler", "scheduled tasks", "schtasks")),
        ("harvest-export-approval", ("export-approval", "export approval", "conversion inputs")),
        ("role-certification", ("role harness", "non-full assets", "non-full")),
        ("briefing-launcher", ("morning briefing", "d14/d18", "d14", "d18")),
        ("d12-auto-merge", ("d12", "auto-merge", "auto merge", "queue→ledger")),
        ("beads-aggregate-freshness", ("beads aggregate", "aggregate freshness", "aggregate staleness")),
        ("hermes-provider", ("provider reachability", "provider execution", "winerror 10013", "restore hermes")),
        ("stage05-freshness", ("fresh output artifact", "stage 05 output freshness")),
        ("routing-integrity", ("routing-integrity", "routing checker", "d17")),
    )
    for key, markers in domains:
        if any(marker in haystack for marker in markers):
            return key
    return ""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def _base(root: Path) -> Path:
    path = root.resolve() / "_warehouse/system_improvement"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _state_path(root: Path) -> Path:
    return _base(root) / "state.json"


def _normalise_compatibility_state(value: Any) -> dict[str, Any]:
    """Keep older/minimal compatibility projections structurally usable."""
    if not isinstance(value, dict):
        raise ValueError("compatibility state projection must be an object")
    goals = value.get("goals", {})
    proposals = value.get("proposals", {})
    if not isinstance(goals, dict) or not isinstance(proposals, dict):
        raise ValueError("compatibility state projection has invalid goals or proposals")
    value.setdefault("version", 2)
    value["goals"] = goals
    value["proposals"] = proposals
    return value


def _read_state(root: Path) -> dict[str, Any]:
    # Beads is the source of truth.  ``state.json`` is only a compatibility projection for
    # older operator tooling, so a present-but-stale projection must never hide a durable
    # lifecycle transition such as approval, supersession, application, or verification.
    projected = _project_state_from_beads(root)
    if projected["goals"] or projected["proposals"]:
        return projected

    path = _state_path(root)
    if not path.exists():
        return projected
    try:
        return _normalise_compatibility_state(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        if projected["goals"] or projected["proposals"]:
            return projected
        raise


def _write_state(root: Path, state: dict[str, Any]) -> None:
    path = _state_path(root)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _hash(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]


def _project_state_from_beads(root: Path) -> dict[str, Any]:
    """Rebuild the compatibility projection from canonical Beads lifecycle events."""
    state: dict[str, Any] = {"version": 2, "goals": {}, "proposals": {}}
    try:
        events: list[tuple[str, int, dict[str, Any], str]] = []
        sequence = 0
        for session in iter_sessions(root):
            for message in session.get("messages", []):
                try:
                    event = json.loads(str(message.get("content", "")))
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict) or not event.get("event_type"):
                    continue
                message_created = str(message.get("created_at", _iso(_now())))
                event_time = str(
                    event.get("created_at")
                    or event.get("observed_at")
                    or event.get("reviewed_at")
                    or event.get("superseded_at")
                    or event.get("applied_at")
                    or message_created
                )
                events.append((event_time, sequence, event, message_created))
                sequence += 1
        lifecycle_priority = {
            "goal_created": 0,
            "proposal_registered": 0,
            "goal_heartbeat": 1,
            "proposal_reviewed": 2,
            "proposal_superseded": 2,
            "refinement_applied": 3,
            "refinement_verified": 4,
        }
        events.sort(key=lambda item: (item[0], lifecycle_priority.get(item[2].get("event_type"), 1), item[1]))
        for _event_time, _sequence, event, message_created in events:
                event_type = event.get("event_type")
                if event_type == "goal_created" and event.get("goal_id"):
                    goal_id = str(event["goal_id"])
                    created_at = str(event.get("created_at", message_created))
                    state["goals"][goal_id] = {
                        "id": goal_id,
                        "objective": str(event.get("objective", "")),
                        "status": str(event.get("status", "active")),
                        "created_at": created_at,
                        "last_heartbeat": created_at,
                    }
                elif event_type == "goal_updated" and event.get("goal_id"):
                    goal_id = str(event["goal_id"])
                    goal = state["goals"].setdefault(
                        goal_id,
                        {
                            "id": goal_id,
                            "objective": "recovered from Beads goal update",
                            "status": str(event.get("status", "active")),
                            "created_at": message_created,
                            "last_heartbeat": message_created,
                        },
                    )
                    goal.update({
                        "objective": str(event.get("objective", goal.get("objective", ""))),
                        "status": str(event.get("status", goal.get("status", "active"))),
                    })
                elif event_type == "goal_heartbeat" and event.get("goal_id"):
                    goal_id = str(event["goal_id"])
                    goal = state["goals"].setdefault(
                        goal_id,
                        {
                            "id": goal_id,
                            "objective": "recovered from Beads heartbeat",
                            "status": str(event.get("status", "active")),
                            "created_at": str(event.get("observed_at", message_created)),
                        },
                    )
                    goal["last_heartbeat"] = str(event.get("observed_at", goal.get("last_heartbeat", message_created)))
                elif event_type == "proposal_registered" and event.get("proposal_id"):
                    proposal_id = str(event["proposal_id"])
                    state["proposals"][proposal_id] = {
                        "id": proposal_id,
                        "source": str(event.get("source", "")),
                        "key": str(event.get("key", "")),
                        "title": str(event.get("title", "")),
                        "body": str(event.get("body", "")),
                        "content_hash": str(event.get("content_hash", "")),
                        "semantic_key": str(event.get("semantic_key", "")),
                        "status": str(event.get("status", "proposed")),
                        "created_at": str(event.get("created_at", message_created)),
                    }
                elif event_type == "proposal_reviewed" and event.get("proposal_id"):
                    proposal = state["proposals"].setdefault(
                        str(event["proposal_id"]), {"id": str(event["proposal_id"])}
                    )
                    proposal.update({
                        "status": str(event.get("status", proposal.get("status", "proposed"))),
                        "reviewer": event.get("reviewer"),
                        "reviewed_at": event.get("reviewed_at"),
                    })
                elif event_type == "proposal_superseded" and event.get("proposal_id"):
                    proposal = state["proposals"].setdefault(
                        str(event["proposal_id"]), {"id": str(event["proposal_id"])}
                    )
                    proposal.update({
                        "status": "superseded",
                        "superseded_by_evidence": event.get("evidence"),
                        "superseded_reason": event.get("reason"),
                        "superseded_at": event.get("superseded_at"),
                    })
                elif event_type == "proposal_reobserved" and event.get("proposal_id"):
                    proposal = state["proposals"].setdefault(
                        str(event["proposal_id"]), {"id": str(event["proposal_id"])}
                    )
                    proposal.update({
                        "semantic_key": str(event.get("semantic_key", proposal.get("semantic_key", ""))),
                        "last_observed_at": event.get("observed_at"),
                        "last_observed_source": event.get("source"),
                        "last_observed_title": event.get("title"),
                        "last_observed_content_hash": event.get("content_hash"),
                        "observation_count": int(proposal.get("observation_count", 0)) + 1,
                    })
                elif event_type == "refinement_applied" and event.get("proposal_id"):
                    proposal = state["proposals"].setdefault(
                        str(event["proposal_id"]), {"id": str(event["proposal_id"])}
                    )
                    proposal.update({
                        "status": "applied",
                        "applied_target": event.get("target"),
                        "applied_hash": event.get("content_hash"),
                        "applied_at": event.get("applied_at"),
                        "verification_status": "unverified",
                    })
                elif event_type == "refinement_verified" and event.get("proposal_id"):
                    proposal = state["proposals"].setdefault(
                        str(event["proposal_id"]), {"id": str(event["proposal_id"])}
                    )
                    proposal.update({
                        "verification_status": str(event.get("verification_status", "failed")),
                        "verification_evidence": event.get("evidence"),
                        "verification_hash": event.get("evidence_hash"),
                        "verified_by": event.get("verifier"),
                        "verified_at": event.get("verified_at"),
                    })
    except (OSError, PermissionError, ValueError) as exc:
        raise CanonicalBeadsError(f"canonical Beads projection failed: {exc}") from exc
    return state


def create_goal(root: Path, goal_id: str, objective: str, *, now: datetime | None = None) -> dict[str, Any]:
    if not goal_id.strip() or not objective.strip():
        raise ValueError("goal_id and objective are required")
    state = _read_state(root)
    existing = state["goals"].get(goal_id, {})
    is_new = not bool(existing)
    goal = {
        **existing,
        "id": goal_id,
        "objective": objective,
        "status": existing.get("status", "active"),
        "created_at": existing.get("created_at", _iso(now or _now())),
        "last_heartbeat": existing.get("last_heartbeat", _iso(now or _now())),
    }
    state["goals"][goal_id] = goal
    changed = goal != existing
    if changed:
        _record_transition_bead(
            root,
            f"goal-{'created' if is_new else 'updated'}:{goal_id}",
            {
                "goal_id": goal_id,
                "event_type": "goal_created" if is_new else "goal_updated",
                "objective": objective,
                "status": goal["status"],
                "created_at": goal["created_at"],
            },
        )
        _write_state(root, state)
    return goal


def _record_heartbeat_bead(root: Path, goal_id: str, dedupe_key: str, current: datetime) -> bool:
    """Record one canonical stalled-goal event in a closed Beads session.

    ``inbox.jsonl`` remains a compatibility projection for existing operator tooling;
    it is not the source of truth for heartbeat events.
    """
    session_id = "heartbeat-" + hashlib.sha256(dedupe_key.encode("utf-8")).hexdigest()[:32]
    content = json.dumps({
        "type": "stalled_goal",
        "goal_id": goal_id,
        "dedupe_key": dedupe_key,
        "created_at": _iso(current),
        "next_action": "run preflight and assign a bounded next action",
    }, sort_keys=True)
    return _record_durable_session_event(
        root, session_id, f"heartbeat:{goal_id}", content, allow_existing_different=True
    )


def _record_durable_session_event(
    root: Path,
    session_id: str,
    goal_id: str,
    content: str,
    *,
    max_messages: int = 2,
    allow_existing_different: bool = False,
) -> bool:
    """Create or complete one idempotent Beads event, including crash recovery.

    Session creation and message append are separate filesystem operations. A retry must resume
    an orphaned active session and must never treat an empty session as proof that the event was
    already durably recorded.
    """
    try:
        session = resume_session(root, session_id)
    except FileNotFoundError:
        create_session(root, session_id, goal_id, "system_health", max_messages=max_messages)
        append_message(root, session_id, "system", content)
        close_session(root, session_id, "completed")
        return True

    matching = [item for item in session["messages"] if item.get("content") == content]
    if matching:
        if session["status"] == "active":
            close_session(root, session_id, "completed")
        return False
    if session["status"] != "active":
        if allow_existing_different:
            return False
        raise RuntimeError(f"durable Beads event session {session_id} is closed with another payload")
    append_message(root, session_id, "system", content)
    close_session(root, session_id, "completed")
    return True


def _record_transition_bead(
    root: Path,
    event_id: str,
    payload: dict[str, Any],
    *,
    allow_existing_different: bool = False,
) -> bool:
    """Persist one improvement lifecycle transition as a closed neutral Beads session."""
    session_id = "improvement-" + hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:40]
    subject = payload.get("proposal_id") or payload.get("goal_id") or event_id
    return _record_durable_session_event(
        root,
        session_id,
        f"self-improvement:{subject}",
        json.dumps(payload, sort_keys=True),
        allow_existing_different=allow_existing_different,
    )


def heartbeat(root: Path, *, now: datetime | None = None, stall_after_hours: int = 24) -> dict[str, Any]:
    current = now or _now()
    state = _read_state(root)
    stalled: list[str] = []
    inbox_created = 0
    inbox_path = _base(root) / "inbox.jsonl"
    existing_keys = set()
    compatibility_inbox_entries: list[dict[str, Any]] = []
    if inbox_path.exists():
        for line in inbox_path.read_text(encoding="utf-8").splitlines():
            try:
                existing_keys.add(json.loads(line)["dedupe_key"])
            except (ValueError, KeyError):
                continue
    for goal_id, goal in state["goals"].items():
        if goal.get("status") != "active":
            continue
        last = datetime.fromisoformat(goal["last_heartbeat"])
        if (current - last).total_seconds() > stall_after_hours * 3600:
            stalled.append(goal_id)
            dedupe_key = f"heartbeat:{goal_id}:{current.date().isoformat()}"
            if dedupe_key not in existing_keys and _record_heartbeat_bead(root, goal_id, dedupe_key, current):
                compatibility_inbox_entries.append({
                    "type": "stalled_goal",
                    "goal_id": goal_id,
                    "dedupe_key": dedupe_key,
                    "created_at": _iso(current),
                    "next_action": "run preflight and assign a bounded next action",
                })
                inbox_created += 1
        goal["last_heartbeat"] = _iso(current)
        _record_transition_bead(
            root,
            f"goal-heartbeat:{goal_id}:{current.date().isoformat()}",
            {
                "goal_id": goal_id,
                "event_type": "goal_heartbeat",
                "observed_at": _iso(current),
                "status": goal.get("status"),
                "stalled": goal_id in stalled,
            },
            allow_existing_different=True,
        )
    _write_state(root, state)
    if compatibility_inbox_entries:
        with inbox_path.open("a", encoding="utf-8") as handle:
            for entry in compatibility_inbox_entries:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
    return {"stalled_goals": stalled, "inbox_created": inbox_created}


def inspect_loop(root: Path, *, now: datetime | None = None, stall_after_hours: int = 24) -> dict[str, Any]:
    """Return a read-only health report for the persistent improvement loop."""
    state_path = _state_path(root)
    try:
        state = _read_state(root)
    except CanonicalBeadsError as exc:
        return {
            "status": "blocked",
            "goals": 0,
            "active_goals": 0,
            "stalled_goals": [],
            "proposals": 0,
            "pending_review": 0,
            "superseded": 0,
            "unverified_applied": 0,
            "failed_verifications": 0,
            "reason": str(exc),
        }
    if not state_path.exists() and not state.get("goals") and not state.get("proposals"):
        return {"status": "missing", "goals": 0, "proposals": 0, "reason": "state.json and Beads lifecycle events are absent"}
    current = now or _now()
    active = [goal for goal in state.get("goals", {}).values() if goal.get("status") == "active"]
    stalled = []
    for goal in active:
        last = datetime.fromisoformat(goal["last_heartbeat"])
        if (current - last).total_seconds() > stall_after_hours * 3600:
            stalled.append(goal["id"])
    pending_review = sum(
        1 for item in state.get("proposals", {}).values() if item.get("status") == "proposed"
    )
    superseded = sum(
        1 for item in state.get("proposals", {}).values() if item.get("status") == "superseded"
    )
    unverified_applied = sum(
        1 for item in state.get("proposals", {}).values()
        if item.get("status") == "applied" and item.get("verification_status") != "passed"
    )
    failed_verifications = sum(
        1 for item in state.get("proposals", {}).values()
        if item.get("status") == "applied" and item.get("verification_status") == "failed"
    )
    if not active or stalled:
        status = "blocked"
    elif pending_review or unverified_applied:
        status = "attention"
    else:
        status = "healthy"
    return {
        "status": status,
        "goals": len(state.get("goals", {})),
        "active_goals": len(active),
        "stalled_goals": stalled,
        "proposals": len(state.get("proposals", {})),
        "pending_review": pending_review,
        "superseded": superseded,
        "unverified_applied": unverified_applied,
        "failed_verifications": failed_verifications,
    }


def register_stage05_proposals(root: Path, output_path: Path) -> list[str]:
    content = output_path.read_text(encoding="utf-8", errors="replace")
    matches = list(_PROPOSAL_RE.finditer(content))
    state = _read_state(root)
    ids: list[str] = []
    transition_events: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        body_end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        title = match.group(2).strip()
        body = content[match.end():body_end].strip()
        content_hash = _hash(title, body)
        semantic_key = _semantic_proposal_key(title, body)
        existing_id = next(
            (
                item_id for item_id, item in state["proposals"].items()
                if item.get("key") == match.group(1)
                and item.get("title") == title
                and item.get("content_hash") == content_hash
                and item.get("status") in {"proposed", "approved", "applied", "superseded"}
            ),
            None,
        )
        if existing_id:
            ids.append(existing_id)
            continue

        semantic_existing_id = next(
            (
                item_id for item_id, item in state["proposals"].items()
                if item.get("status") == "proposed"
                and semantic_key
                and (
                    item.get("semantic_key")
                    or _semantic_proposal_key(str(item.get("title", "")), str(item.get("body", "")))
                ) == semantic_key
            ),
            None,
        )
        if semantic_existing_id:
            existing = state["proposals"][semantic_existing_id]
            if (
                existing.get("last_observed_source") == str(output_path.resolve())
                and existing.get("last_observed_content_hash") == content_hash
            ):
                ids.append(semantic_existing_id)
                continue
            observed_at = _iso(_now())
            existing["semantic_key"] = semantic_key
            existing["last_observed_at"] = observed_at
            existing["last_observed_source"] = str(output_path.resolve())
            existing["last_observed_title"] = title
            existing["last_observed_content_hash"] = content_hash
            existing["observation_count"] = int(existing.get("observation_count", 0)) + 1
            transition_events.append({
                "proposal_id": semantic_existing_id,
                "event_type": "proposal_reobserved",
                "semantic_key": semantic_key,
                "source": str(output_path.resolve()),
                "key": match.group(1),
                "title": title,
                "content_hash": content_hash,
                "observed_at": observed_at,
            })
            ids.append(semantic_existing_id)
            continue
        # The identity is content-based rather than pass-file-based. Repeated evidence should
        # refresh an existing review item, not create an unbounded duplicate queue.
        proposal_id = "stage05-" + _hash(match.group(1), title, body)
        proposal = {
            "id": proposal_id,
            "source": str(output_path.resolve()),
            "key": match.group(1),
            "title": title,
            "body": body,
            "content_hash": content_hash,
            "semantic_key": semantic_key,
            "status": "proposed",
            "created_at": _iso(_now()),
        }
        if proposal_id not in state["proposals"]:
            state["proposals"][proposal_id] = proposal
            transition_events.append({
                "proposal_id": proposal_id,
                "event_type": "proposal_registered",
                "source": str(output_path.resolve()),
                "key": proposal["key"],
                "title": proposal["title"],
                "body": proposal["body"],
                "content_hash": proposal["content_hash"],
                "semantic_key": proposal["semantic_key"],
                "status": "proposed",
                "created_at": proposal["created_at"],
            })
        ids.append(proposal_id)
    for event in transition_events:
        event_id = (
            f"proposal-reobserved:{event['proposal_id']}:{event.get('source', '')}:"
            f"{event.get('content_hash', '')}"
            if event.get("event_type") == "proposal_reobserved"
            else f"proposal:{event['proposal_id']}:{event['event_type']}:{event.get('content_hash', '')}"
        )
        _record_transition_bead(
            root,
            event_id,
            event,
            allow_existing_different=event.get("event_type") == "proposal_reobserved",
        )
    if transition_events:
        _write_state(root, state)
    return ids


def reconcile_obsolete_proposals(
    root: Path,
    *,
    provider_healthy: bool = False,
    output_fresh: bool = False,
    evidence: str = "",
) -> list[str]:
    """Supersede only high-confidence historical findings contradicted by runtime evidence.

    Supersession is not approval, rejection, or application. It prevents an already-resolved
    diagnostic from remaining actionable while preserving the proposal and a Beads transition
    receipt for audit and replay.
    """
    if not evidence.strip():
        raise ValueError("supersession evidence is required")
    state = _read_state(root)
    changed: list[tuple[str, str]] = []
    for proposal_id, proposal in state.get("proposals", {}).items():
        if proposal.get("status") != "proposed":
            continue
        haystack = f"{proposal.get('title', '')}\n{proposal.get('body', '')}".lower()
        reason = None
        if provider_healthy and any(marker in haystack for marker in (
            "provider reachability", "provider execution remains unavailable", "winerror 10013",
            "socket access forbidden", "restore hermes",
        )):
            reason = "latest Hermes/RLM runtime receipt is provider-healthy"
        elif output_fresh and any(marker in haystack for marker in (
            "no fresh output artifact", "latest stage 05 run produced no fresh output",
        )):
            reason = "latest Stage 05 output passed the freshness contract"
        if reason:
            changed.append((str(proposal_id), reason))
            proposal.update({
                "status": "superseded",
                "superseded_by_evidence": evidence,
                "superseded_reason": reason,
                "superseded_at": _iso(_now()),
            })
    if not changed:
        return []
    for proposal_id, reason in changed:
        _record_transition_bead(
            root,
            f"supersede:{proposal_id}:{evidence}",
            {
                "proposal_id": proposal_id,
                "event_type": "proposal_superseded",
                "status": "superseded",
                "evidence": evidence,
                "reason": reason,
                "superseded_at": state["proposals"][proposal_id]["superseded_at"],
            },
        )
    _write_state(root, state)
    return [proposal_id for proposal_id, _reason in changed]


def reconcile_stage05_runtime(root: Path) -> list[str]:
    """Use the latest model-free Stage 05 receipt to retire contradicted diagnostics."""
    root = root.resolve()
    log_dir = root / "_warehouse/tools/stage05/logs"
    output_dir = root / "ai_workspace/stages/05_self_improvement/output"
    logs = sorted(log_dir.glob("stage05_*.log"), key=lambda path: path.stat().st_mtime) if log_dir.exists() else []
    outputs = sorted(output_dir.glob("*STAGE05*.md"), key=lambda path: path.stat().st_mtime) if output_dir.exists() else []
    if not logs or not outputs:
        return []
    log = logs[-1]
    output = outputs[-1]
    text = log.read_text(encoding="utf-8", errors="replace")
    provider_healthy = bool(
        re.search(r'"mode"\s*:\s*"hermes_rlm"', text)
        and re.search(r'"provider_error"\s*:\s*null', text)
    )
    output_fresh = False
    try:
        first_line = text.splitlines()[0]
        stamp = first_line[first_line.index("[") + 1:first_line.index("]")]
        started_at = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").timestamp()
        output_fresh = output.stat().st_mtime >= started_at
    except (IndexError, ValueError, OSError):
        pass
    models = re.findall(r'"model"\s*:\s*"([^"]+)"', text)
    model = models[-1] if models else "unknown"
    evidence = (
        f"{log.resolve()}|mode={'hermes_rlm' if provider_healthy else 'not-healthy'}|"
        f"model={model}|output={output.resolve()}|fresh={str(output_fresh).lower()}"
    )
    return reconcile_obsolete_proposals(
        root,
        provider_healthy=provider_healthy,
        output_fresh=output_fresh,
        evidence=evidence,
    )


def review_proposal(root: Path, proposal_id: str, reviewer: str, *, approved: bool) -> dict[str, Any]:
    if not reviewer.strip():
        raise ValueError("reviewer is required")
    state = _read_state(root)
    try:
        proposal = state["proposals"][proposal_id]
    except KeyError as exc:
        raise KeyError(f"unknown proposal: {proposal_id}") from exc
    proposal["status"] = "approved" if approved else "rejected"
    proposal["reviewer"] = reviewer
    proposal["reviewed_at"] = _iso(_now())
    _record_transition_bead(
        root,
        f"review:{proposal_id}:{proposal['status']}:{proposal['reviewer']}:{proposal['reviewed_at']}",
        {
            "proposal_id": proposal_id,
            "event_type": "proposal_reviewed",
            "status": proposal["status"],
            "reviewer": reviewer,
            "reviewed_at": proposal["reviewed_at"],
        },
    )
    _write_state(root, state)
    return proposal


def apply_approved_refinement(
    root: Path, proposal_id: str, relative_target: str, content: str, reviewer: str
) -> dict[str, Any]:
    state = _read_state(root)
    proposal = state["proposals"].get(proposal_id)
    if not proposal or proposal.get("status") != "approved":
        raise PermissionError("refinement proposal must be approved before application")
    if not reviewer.strip():
        raise ValueError("reviewer is required")
    target = Path(relative_target)
    if target.is_absolute() or ".." in target.parts or target.name in _IMMUTABLE_NAMES:
        raise PermissionError("target is immutable or outside the refinement boundary")
    target_path = _base(root) / "supplemental" / target
    target_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_dir = _base(root) / "snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    previous = target_path.read_text(encoding="utf-8") if target_path.exists() else None
    snapshot = {
        "proposal_id": proposal_id,
        "target": str(target),
        "previous": previous,
        "new_hash": _hash(content),
        "reviewer": reviewer,
        "created_at": _iso(_now()),
    }
    (snapshot_dir / f"{proposal_id}-{snapshot['new_hash']}.json").write_text(
        json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
    )
    target_path.write_text(content, encoding="utf-8")
    proposal["status"] = "applied"
    proposal["applied_target"] = str(target)
    proposal["applied_hash"] = snapshot["new_hash"]
    proposal["applied_by"] = reviewer
    proposal["verification_status"] = "unverified"
    _record_transition_bead(
        root,
        f"apply:{proposal_id}:{snapshot['new_hash']}",
        {
            "proposal_id": proposal_id,
            "event_type": "refinement_applied",
            "status": "applied",
            "target": str(target),
            "content_hash": snapshot["new_hash"],
            "reviewer": reviewer,
            "applied_at": snapshot["created_at"],
        },
    )
    _write_state(root, state)
    return proposal


def verify_applied_refinement(
    root: Path, proposal_id: str, evidence: str, verifier: str, *, passed: bool = True
) -> dict[str, Any]:
    """Record the bounded post-application outcome required to close self-improvement."""
    if not verifier.strip():
        raise ValueError("verifier is required")
    evidence = evidence.strip()
    if not evidence:
        raise ValueError("verification evidence is required")
    if len(evidence) > 20_000:
        raise ValueError("verification evidence exceeds the bounded receipt limit")
    state = _read_state(root)
    proposal = state["proposals"].get(proposal_id)
    if not proposal or proposal.get("status") != "applied":
        raise PermissionError("only an applied refinement can be verified")
    verified_at = _iso(_now())
    evidence_hash = _hash(evidence)
    verification_status = "passed" if passed else "failed"
    proposal.update({
        "verification_status": verification_status,
        "verification_evidence": evidence,
        "verification_hash": evidence_hash,
        "verified_by": verifier,
        "verified_at": verified_at,
    })
    _record_transition_bead(
        root,
        f"verify:{proposal_id}:{verification_status}:{evidence_hash}",
        {
            "proposal_id": proposal_id,
            "event_type": "refinement_verified",
            "verification_status": verification_status,
            "evidence": evidence,
            "evidence_hash": evidence_hash,
            "verifier": verifier,
            "verified_at": verified_at,
        },
    )
    _write_state(root, state)
    return proposal


def main() -> int:
    parser = argparse.ArgumentParser(description="Run or inspect the Genesis improvement loop")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--heartbeat", action="store_true")
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--register-stage05", action="store_true")
    parser.add_argument("--reconcile-stage05", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-proposal")
    parser.add_argument("--verify-refinement")
    parser.add_argument("--evidence-file", type=Path)
    parser.add_argument("--verification-failed", action="store_true")
    parser.add_argument("--reviewer")
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument("--approve", action="store_true")
    decision.add_argument("--reject", action="store_true")
    args = parser.parse_args()
    if args.register_stage05:
        if not args.output:
            parser.error("--register-stage05 requires --output")
        print(json.dumps(register_stage05_proposals(args.root, args.output), indent=2))
        return 0
    if args.reconcile_stage05:
        print(json.dumps(reconcile_stage05_runtime(args.root), indent=2))
        return 0
    if args.review_proposal:
        if not args.reviewer or not (args.approve or args.reject):
            parser.error("--review-proposal requires --reviewer and --approve or --reject")
        print(json.dumps(review_proposal(args.root, args.review_proposal, args.reviewer, approved=args.approve), indent=2))
        return 0
    if args.verify_refinement:
        if not args.reviewer or not args.evidence_file:
            parser.error("--verify-refinement requires --reviewer and --evidence-file")
        evidence = args.evidence_file.read_text(encoding="utf-8", errors="replace")
        print(json.dumps(
            verify_applied_refinement(
                args.root,
                args.verify_refinement,
                evidence,
                args.reviewer,
                passed=not args.verification_failed,
            ),
            indent=2,
        ))
        return 0
    if args.heartbeat:
        print(json.dumps(heartbeat(args.root), indent=2))
        return 0
    print(json.dumps(inspect_loop(args.root), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
