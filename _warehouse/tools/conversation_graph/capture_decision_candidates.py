#!/usr/bin/env python3
"""Capture high-signal harvest entries into the local pending-node review queue.

This is intentionally deterministic and local. It keeps decision capture alive when the
model conversion stage is waiting for an export approval, without pretending that a raw
conversation snippet is already an approved institutional-memory node.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

try:
    from ..system_health.beads_session_store import (
        append_message,
        close_session,
        create_session,
        iter_sessions,
        resume_session,
    )
except ImportError:  # direct script compatibility
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from _warehouse.tools.system_health.beads_session_store import (
        append_message,
        close_session,
        create_session,
        iter_sessions,
        resume_session,
    )


SECTION_TYPES = {
    "DECISION": "decision",
    "CONTEXT": "context",
    "INSIGHT": "insight",
    "LESSON": "lesson",
}

_MARKED_SECTION = re.compile(
    r"^\s*(?:#{1,6}\s*)?(DECISION|CONTEXT|INSIGHT|LESSON)\b"
    r"(?:\s*\([^)]*\))?\s*:?\s*(.*)$",
    re.IGNORECASE,
)


def _signals(queue_file: Path) -> list[tuple[str, str, str]]:
    current_type = None
    current_header = None
    found: list[tuple[str, str, str]] = []
    for raw in queue_file.read_text(encoding="utf-8", errors="replace").splitlines():
        heading = re.match(r"^##\s+(DECISION|CONTEXT|INSIGHT|LESSON)\b", raw.strip(), re.I)
        if heading:
            current_type = heading.group(1).upper()
            current_header = None
            continue
        if current_type and raw.startswith("**["):
            current_header = raw.strip("*")
            continue
        if current_type and current_header and raw.strip() and not raw.startswith("---"):
            text = re.sub(r"\s+", " ", raw).strip()
            found.append((current_type, current_header, text[:1000]))
            current_header = None
    return found


def _marked_signals(content: str) -> list[tuple[str, str]]:
    """Extract only explicit knowledge markers from a canonical message.

    A normal conversational mention of a decision is not enough. The message must deliberately
    start a ``DECISION``, ``CONTEXT``, ``INSIGHT``, or ``LESSON`` section. This keeps the
    projection useful without turning every worker status update into institutional memory.
    """
    found: list[tuple[str, str]] = []
    current_type: str | None = None
    body: list[str] = []

    def flush() -> None:
        nonlocal current_type, body
        if current_type:
            value = re.sub(r"\s+", " ", " ".join(body)).strip()
            if value:
                found.append((current_type, value[:1000]))
        current_type = None
        body = []

    for raw in content.splitlines():
        match = _MARKED_SECTION.match(raw)
        if match:
            flush()
            current_type = match.group(1).upper()
            inline = match.group(2).strip()
            if inline:
                body.append(inline)
            continue
        if current_type is None:
            continue
        if raw.strip() == "---":
            flush()
            continue
        # Queue-style attribution is provenance, not the node body.
        if re.match(r"^\s*\*\*\[[^]]+\]", raw) and not body:
            continue
        if raw.strip():
            body.append(raw.strip())
    flush()
    return found


def _record_queue_candidate_bead(
    beads_root: Path,
    target: Path,
    source_queue: Path,
    node_type: str,
    header: str,
    body: str,
    content: str,
) -> None:
    """Persist the queue projection's source event before relying on its markdown file.

    The candidate file is a review projection. The canonical event retains enough content and
    provenance to recreate it after a crash between the Beads commit and projection write.
    """
    digest = target.stem.removeprefix("harvest-candidate-")
    session_id = f"harvest-candidate-{digest}"
    event = {
        "event_type": "harvest_candidate_captured",
        "candidate_id": target.stem,
        "candidate_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "candidate_path": str(target.resolve()),
        "source_queue": str(source_queue.resolve()),
        "source_session": header,
        "node_type": SECTION_TYPES[node_type],
        "body": body,
        "content": content,
    }
    serialized = json.dumps(event, ensure_ascii=False, sort_keys=True)
    try:
        session = resume_session(beads_root, session_id)
    except FileNotFoundError:
        create_session(
            beads_root,
            session_id,
            "decision-harvest",
            "guardian",
            max_messages=2,
            max_message_chars=100_000,
        )
        append_message(beads_root, session_id, "system", serialized)
        close_session(beads_root, session_id, "completed")
        return

    matching = [message for message in session["messages"] if message.get("content") == serialized]
    if matching:
        if session["status"] == "active":
            close_session(beads_root, session_id, "completed")
        return
    if session["status"] != "active":
        raise RuntimeError(f"candidate capture Beads session is closed with another payload: {session_id}")
    append_message(beads_root, session_id, "system", serialized)
    close_session(beads_root, session_id, "completed")


def capture_candidates(
    queue_files: list[Path], pending_dir: Path, *, beads_root: Path | None = None
) -> list[Path]:
    if beads_root is None:
        raise PermissionError("queue candidate capture requires an explicit canonical Beads root")
    pending_dir.mkdir(parents=True, exist_ok=True)
    beads_root = beads_root.resolve()
    created: list[Path] = []
    for queue_file in queue_files:
        for node_type, header, body in _signals(queue_file):
            digest = hashlib.sha256(f"{queue_file.name}\n{header}\n{body}".encode()).hexdigest()[:16]
            target = pending_dir / f"harvest-candidate-{digest}.md"
            content = (
                "---\n"
                f"name: harvest-candidate-{digest}\n"
                f"type: {SECTION_TYPES[node_type]}\n"
                "tags: [harvest-candidate, guardian-signal]\n"
                "relevance: [ceo-genesis-holdings]\n"
                "strength: 4\n"
                f"date: {queue_file.name[6:16] if queue_file.name.startswith('QUEUE_') else 'unknown'}\n"
                f"source-session: {header}\n"
                f"source-queue: {queue_file.name}\n"
                "status: pending-approval\n"
                "---\n\n"
                f"# Harvest candidate ({node_type.lower()})\n\n{body}\n"
            )
            _record_queue_candidate_bead(
                beads_root, target, queue_file, node_type, header, body, content
            )
            if target.exists():
                if target.read_text(encoding="utf-8") != content:
                    raise RuntimeError(f"candidate projection collision: {target}")
                continue
            target.write_text(content, encoding="utf-8")
            created.append(target)
    return created


def capture_beads_candidates(root: Path, pending_dir: Path) -> list[Path]:
    """Project explicit signals from validated Beads sessions into pending review candidates.

    Beads remains the canonical session/event layer. The markdown files created here are a
    review queue projection only; they are never promoted automatically and are content-addressed
    to the originating session message and signal body.
    """
    pending_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for session in iter_sessions(root):
        session_id = str(session["session_id"])
        bead_path = str(session.get("bead_path", ""))
        for message in session.get("messages", []):
            message_id = str(message.get("message_id", ""))
            for node_type, body in _marked_signals(str(message.get("content", ""))):
                digest = hashlib.sha256(
                    f"beads\n{session_id}\n{message_id}\n{node_type}\n{body}".encode("utf-8")
                ).hexdigest()[:16]
                target = pending_dir / f"harvest-candidate-{digest}.md"
                if target.exists():
                    continue
                created.append(target)
                target.write_text(
                    "---\n"
                    f"name: harvest-candidate-{digest}\n"
                    f"type: {SECTION_TYPES[node_type]}\n"
                    "tags: [harvest-candidate, beads-signal]\n"
                    "relevance: [ceo-genesis-holdings]\n"
                    "strength: 4\n"
                    f"date: {str(session.get('created_at', 'unknown'))[:10]}\n"
                    f"source-session: {session_id}\n"
                    f"source-message: {message_id}\n"
                    f"source-role: {message.get('role', 'unknown')}\n"
                    f"source-queue: beads-session:{session_id}\n"
                    f"source-bead: {bead_path}\n"
                    "status: pending-approval\n"
                    "---\n\n"
                    f"# Beads harvest candidate ({node_type.lower()})\n\n{body}\n",
                    encoding="utf-8",
                )
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture local pending KG candidates")
    parser.add_argument("--queue-dir", required=True, type=Path)
    parser.add_argument("--pending-dir", required=True, type=Path)
    parser.add_argument("--beads-root", type=Path, required=True)
    args = parser.parse_args()
    files = sorted(
        [*args.queue_dir.glob("QUEUE_*.md"), *args.queue_dir.glob("HERMES_*.md"), *args.queue_dir.glob("CEO_DELEGATED_*.md")]
    )
    created = capture_candidates(files, args.pending_dir, beads_root=args.beads_root)
    created.extend(capture_beads_candidates(args.beads_root, args.pending_dir))
    print(f"Local harvest candidates created: {len(created)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
