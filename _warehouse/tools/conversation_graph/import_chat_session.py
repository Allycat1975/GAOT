#!/usr/bin/env python3
"""Import a local Claude JSONL transcript into the canonical Beads session store.

This is a model-free adapter. Raw transcript files remain external source evidence, while the
user/assistant text messages needed for durable session continuity are retained as hash-chained
Beads events. Knowledge-graph candidates are a later, review-only projection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _warehouse.tools.system_health.beads_session_store import (
    append_message,
    close_session,
    create_session,
    resume_session,
)


MAX_MESSAGES = 1000
MAX_MESSAGE_CHARS = 100_000


def _text_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "\n".join(parts).strip()


def _load_messages(transcript: Path) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for line_number, raw in enumerate(transcript.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if item.get("type") not in {"user", "assistant"}:
            continue
        message = item.get("message") or {}
        text = _text_content(message.get("content"))
        if not text:
            continue
        if len(text) > MAX_MESSAGE_CHARS:
            raise ValueError(f"message on JSONL line {line_number} exceeds the Beads character bound")
        role = "operator" if message.get("role") == "user" else "assistant"
        messages.append({
            "message_id": f"source-{line_number}-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}",
            "role": role,
            "content": text,
        })
    if len(messages) + 1 > MAX_MESSAGES:
        raise ValueError("chat transcript exceeds the Beads message bound")
    return messages


def _base_session_id(transcript: Path, workspace: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", transcript.stem)
    scope = re.sub(r"[^A-Za-z0-9._-]", "_", workspace.strip()) or "unknown"
    value = f"chat-{scope}-{stem}"
    return value[:80]


def _source_hash(transcript: Path) -> str:
    return hashlib.sha256(transcript.read_bytes()).hexdigest()


def _metadata_message(transcript: Path, workspace: str, digest: str) -> dict[str, str]:
    return {
        "message_id": "chat-import-metadata",
        "role": "system",
        "content": json.dumps({
            "type": "chat_import",
            "source_file": transcript.name,
            "workspace": workspace,
            "source_sha256": digest,
        }, sort_keys=True),
    }


def import_chat_session(root: Path, transcript: Path, *, workspace: str) -> dict[str, Any]:
    """Import one transcript, returning ``imported`` or idempotent ``existing`` status."""
    root = root.resolve()
    transcript = transcript.resolve()
    if not transcript.is_file():
        raise FileNotFoundError(f"chat transcript not found: {transcript}")
    digest = _source_hash(transcript)
    messages = [_metadata_message(transcript, workspace, digest), *_load_messages(transcript)]
    session_id = _base_session_id(transcript, workspace)

    try:
        session = resume_session(root, session_id)
    except FileNotFoundError:
        session = None

    if session is not None:
        prior_metadata = next(
            (item for item in session["messages"] if item.get("message_id") == "chat-import-metadata"),
            None,
        )
        if prior_metadata and digest in prior_metadata.get("content", ""):
            return {"status": "existing", "session_id": session_id, "messages": len(session["messages"])}
        if session["status"] in {"completed", "failed", "cancelled"}:
            revision = digest[:10]
            session_id = f"{session_id[:69]}-{revision}"
            session = None

    if session is None:
        create_session(
            root,
            session_id,
            f"chat-harvest:{workspace}",
            "chat_harvester",
            max_messages=MAX_MESSAGES,
            max_message_chars=MAX_MESSAGE_CHARS,
        )
        session = resume_session(root, session_id)

    existing_ids = {item.get("message_id") for item in session["messages"]}
    for message in messages:
        if message["message_id"] in existing_ids:
            continue
        append_message(root, session_id, message["role"], message["content"], message_id=message["message_id"])
    closed = close_session(root, session_id, "completed")
    return {"status": "imported", "session_id": session_id, "messages": len(resume_session(root, session_id)["messages"]), "session": closed}


def main() -> int:
    parser = argparse.ArgumentParser(description="Import one local chat JSONL transcript into Beads")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--session-path", type=Path, required=True)
    parser.add_argument("--workspace", required=True)
    args = parser.parse_args()
    print(json.dumps(import_chat_session(args.root, args.session_path, workspace=args.workspace), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
