"""Canonical durable RLM session/message storage backed by Genesis Beads."""
from __future__ import annotations

import hashlib
import json
import re
import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .role_activation import assert_role_continuity
except ImportError:  # direct script compatibility
    from role_activation import assert_role_continuity

SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
ROLES = {"system", "operator", "worker", "reviewer", "guardian", "assistant"}
TERMINAL_STATUSES = {"completed", "failed", "cancelled"}
EVENT_PREFIX = "<!-- BEADS_EVENT "
EVENT_SUFFIX = " -->"
ROLE_PREFIX = "<!-- ROLE_ACTIVATION "
ROLE_SUFFIX = " -->"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe_session_id(value: str) -> str:
    if not SESSION_ID.fullmatch(value):
        raise ValueError("invalid session id")
    return value


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _beads_dir(root: Path) -> Path:
    return root.resolve() / "_beads"


def _atomic_replace(path: Path, text: str) -> None:
    """Replace one canonical Beads file without exposing a partial write to readers."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    text = text.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) != 3:
        return {}, text
    values: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            values[key.strip()] = value.strip()
    return values, parts[2]


def _session_files(root: Path) -> list[Path]:
    beads = _beads_dir(root)
    return sorted(beads.glob("*_SESSION_*.md")) if beads.exists() else []


def _find_session_file(root: Path, session_id: str) -> Path | None:
    for path in _session_files(root):
        frontmatter, _ = _split_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if frontmatter.get("source") == "rlm-session" and frontmatter.get("session_id") == session_id:
            return path
    return None


def _read_session(path: Path) -> tuple[dict[str, Any], str]:
    frontmatter, body = _split_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    if frontmatter.get("source") != "rlm-session":
        raise ValueError(f"not an RLM session Bead: {path.name}")
    try:
        session = {
            "session_id": frontmatter["session_id"],
            "goal_id": frontmatter["goal_id"],
            "owner": frontmatter["owner"],
            "status": frontmatter.get("status", "active"),
            "created_at": frontmatter["created_at"],
            "updated_at": frontmatter.get("updated_at", frontmatter["created_at"]),
            "budget": {
                "max_messages": int(frontmatter.get("max_messages", "100")),
                "max_message_chars": int(frontmatter.get("max_message_chars", "20000")),
            },
            "bead_path": str(path),
        }
    except (KeyError, ValueError) as exc:
        raise ValueError(f"invalid RLM session Bead metadata: {path.name}") from exc
    _validate_marker_for_session(_session_role_activation(body), session["session_id"])
    return session, body


def _read_messages(body: str) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    previous_hash: str | None = None
    for line_number, line in enumerate(body.splitlines(), 1):
        if not line.startswith(EVENT_PREFIX) or not line.endswith(EVENT_SUFFIX):
            continue
        try:
            item = json.loads(line[len(EVENT_PREFIX):-len(EVENT_SUFFIX)])
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid Beads session event on line {line_number}") from exc
        if item.get("event_type") != "message":
            continue
        if item.get("prev_hash") != previous_hash:
            raise ValueError(f"session message chain is broken on line {line_number}")
        expected = item.get("message_hash")
        payload = {key: value for key, value in item.items() if key != "message_hash"}
        if expected != _hash(payload):
            raise ValueError(f"session message hash is invalid on line {line_number}")
        messages.append(item)
        previous_hash = expected
    return messages


def _session_role_activation(body: str) -> dict[str, Any]:
    """Read the immutable activation marker bound when the session was created."""
    for line in body.splitlines():
        if line.startswith(ROLE_PREFIX) and line.endswith(ROLE_SUFFIX):
            try:
                marker = json.loads(line[len(ROLE_PREFIX):-len(ROLE_SUFFIX)])
            except json.JSONDecodeError as exc:
                raise ValueError("invalid session role activation marker") from exc
            if not isinstance(marker, dict):
                raise ValueError("session role activation marker must be an object")
            if marker.get("state") == "ACTIVE":
                assert_role_continuity(
                    marker,
                    str(marker.get("avatar_id", "")),
                    str(marker.get("role_id", "")),
                )
            return marker
    return {"state": "NEUTRAL"}


def _validate_marker_for_session(marker: dict[str, Any], session_id: str) -> None:
    """Enforce that an active identity is bound to the session it claims to run."""
    if marker.get("state") != "ACTIVE":
        return
    assert_role_continuity(
        marker,
        str(marker.get("avatar_id", "")),
        str(marker.get("role_id", "")),
    )
    if marker.get("session_id") != session_id:
        raise PermissionError("role activation marker is bound to another session")


def create_session(root: Path, session_id: str, goal_id: str, owner: str, *, max_messages: int = 100,
                   max_message_chars: int = 20_000, role_activation: dict[str, Any] | None = None) -> dict[str, Any]:
    _safe_session_id(session_id)
    if not goal_id.strip() or not owner.strip():
        raise ValueError("goal_id and owner are required")
    if not 1 <= max_messages <= 1000:
        raise ValueError("message budget is outside the safe bound")
    if not 100 <= max_message_chars <= 100_000:
        raise ValueError("message character budget is outside the safe bound")
    existing_path = _find_session_file(root, session_id)
    if existing_path:
        existing, body = _read_session(existing_path)
        if existing["goal_id"] != goal_id or existing["owner"] != owner:
            raise ValueError("session id already exists for another goal or owner")
        requested_marker = role_activation or {"state": "NEUTRAL"}
        _validate_marker_for_session(requested_marker, session_id)
        if _session_role_activation(body) != requested_marker:
            raise PermissionError("session activation marker cannot change")
        return existing
    requested_marker = role_activation or {"state": "NEUTRAL"}
    _validate_marker_for_session(requested_marker, session_id)
    created = _now()
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", session_id)
    path = _beads_dir(root) / f"{created[:10]}_SESSION_genesis_holdings_{safe_name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    activation = json.dumps(requested_marker, sort_keys=True)
    _atomic_replace(
        path,
        "---\n"
        f"id: {_hash({'session_id': session_id, 'created_at': created})[:32]}\n"
        "level: HOLDING\nnode: genesis_holdings\nsource: rlm-session\n"
        f"session_id: {session_id}\ngoal_id: {goal_id}\nowner: {owner}\nstatus: active\n"
        f"created_at: {created}\nupdated_at: {created}\nmax_messages: {max_messages}\n"
        f"max_message_chars: {max_message_chars}\ntags: [rlm, session, durable, beads]\n---\n\n"
        f"# RLM session {session_id}\n\nRole activation marker:\n"
        f"<!-- ROLE_ACTIVATION {activation} -->\n",
    )
    return {
        "session_id": session_id, "goal_id": goal_id, "owner": owner, "status": "active",
        "created_at": created, "updated_at": created,
        "budget": {"max_messages": max_messages, "max_message_chars": max_message_chars},
        "bead_path": str(path),
    }


def append_message(root: Path, session_id: str, role: str, content: str, *, message_id: str | None = None,
                   packet_id: str | None = None, role_activation: dict[str, Any] | None = None) -> dict[str, Any]:
    path = _find_session_file(root, _safe_session_id(session_id))
    if not path:
        raise FileNotFoundError(f"session not found: {session_id}")
    session, body = _read_session(path)
    if session["status"] != "active":
        raise RuntimeError("session is not active")
    if role not in ROLES:
        raise ValueError(f"role must be one of: {', '.join(sorted(ROLES))}")
    if not content.strip():
        raise ValueError("message content is required")
    if len(content) > session["budget"]["max_message_chars"]:
        raise ValueError("message exceeds session character budget")
    bound_marker = _session_role_activation(body)
    incoming_marker = role_activation or {"state": "NEUTRAL"}
    _validate_marker_for_session(incoming_marker, session_id)
    if incoming_marker != bound_marker:
        raise PermissionError("message activation marker does not match the session activation marker")
    if incoming_marker.get("state") == "ACTIVE":
        assert_role_continuity(
            incoming_marker,
            str(incoming_marker.get("avatar_id", "")),
            str(incoming_marker.get("role_id", "")),
        )
    messages = _read_messages(body)
    message_id = message_id or _hash({"session_id": session_id, "role": role, "content": content})[:20]
    for existing in messages:
        if existing.get("message_id") == message_id:
            same = (existing.get("role") == role and existing.get("content") == content
                    and existing.get("packet_id") == packet_id
                    and existing.get("role_activation") == (role_activation or {"state": "NEUTRAL"}))
            if same:
                return existing
            raise ValueError("message id already exists with different content")
    if len(messages) >= session["budget"]["max_messages"]:
        raise RuntimeError("message budget exhausted")
    payload = {
        "event_type": "message", "session_id": session_id, "message_id": message_id,
        "sequence": len(messages) + 1, "role": role, "content": content, "packet_id": packet_id,
        "role_activation": role_activation or {"state": "NEUTRAL"},
        "prev_hash": messages[-1]["message_hash"] if messages else None, "created_at": _now(),
    }
    entry = {**payload, "message_hash": _hash(payload)}
    current_text = path.read_text(encoding="utf-8")
    _atomic_replace(
        path,
        current_text
        + f"{EVENT_PREFIX}{json.dumps(entry, ensure_ascii=False, sort_keys=True)}{EVENT_SUFFIX}\n",
    )
    return entry


def close_session(root: Path, session_id: str, status: str) -> dict[str, Any]:
    """Close a Beads-backed session without rewriting its hash-chained message body."""
    if status not in TERMINAL_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(TERMINAL_STATUSES))}")
    path = _find_session_file(root, _safe_session_id(session_id))
    if not path:
        raise FileNotFoundError(f"session not found: {session_id}")
    session, _ = _read_session(path)
    if session["status"] in TERMINAL_STATUSES:
        if session["status"] != status:
            raise ValueError("session is already closed with another status")
        return session
    text = path.read_text(encoding="utf-8")
    now = _now()
    updated = re.sub(r"(?m)^status:\s*[^\r\n]+$", f"status: {status}", text, count=1)
    updated = re.sub(r"(?m)^updated_at:\s*[^\r\n]+$", f"updated_at: {now}", updated, count=1)
    _atomic_replace(path, updated)
    return {**session, "status": status, "updated_at": now}


def resume_session(root: Path, session_id: str) -> dict[str, Any]:
    path = _find_session_file(root, _safe_session_id(session_id))
    if not path:
        raise FileNotFoundError(f"session not found: {session_id}")
    session, body = _read_session(path)
    return {**session, "messages": _read_messages(body)}


def iter_sessions(root: Path):
    """Yield validated canonical RLM sessions and their messages.

    Consumers such as decision harvesting must read Beads through this boundary rather than
    scraping the markdown files.  Validation deliberately happens before a session is yielded,
    so a broken hash chain cannot silently become institutional-memory input.
    """
    for path in _session_files(root):
        frontmatter, _ = _split_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if frontmatter.get("source") != "rlm-session":
            continue
        session, body = _read_session(path)
        yield {**session, "messages": _read_messages(body)}


def inspect_sessions(root: Path) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    active = messages = rlm_files = 0
    for path in _session_files(root):
        try:
            frontmatter, _ = _split_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
            if frontmatter.get("source") != "rlm-session":
                continue
            rlm_files += 1
            session, body = _read_session(path)
            active += int(session.get("status") == "active")
            messages += len(_read_messages(body))
        except (OSError, PermissionError, ValueError, json.JSONDecodeError) as exc:
            errors.append({"session_id": path.stem, "reason": str(exc)})
    return {
        "status": "healthy" if not errors else "blocked", "storage": "beads", "canonical": True,
        "sessions": rlm_files, "active": active, "messages": messages,
        "errors": len(errors), "error_details": errors[:20],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect or close a Beads-backed RLM session")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--session-id")
    parser.add_argument("--status", choices=sorted(TERMINAL_STATUSES))
    args = parser.parse_args()
    if args.session_id and args.status:
        print(json.dumps(close_session(args.root, args.session_id, args.status), indent=2))
    else:
        print(json.dumps(inspect_sessions(args.root), indent=2))
