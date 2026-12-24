#!/usr/bin/env python3
"""Local, hash-bound review surface for deterministic harvest candidates.

Review actions are evidence only. They never edit a candidate, write the graph, or create an
export approval. A later, separately authorised conversion/acceptance step must consume the
review ledger.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

try:
    from ..system_health.beads_session_store import (
        append_message,
        close_session,
        create_session,
        resume_session,
    )
    from ..role_harness_audit import build_report as build_role_harness_report
    from ..system_health.self_improvement_loop import (
        _read_state,
        review_proposal,
    )
except ImportError:  # direct script compatibility
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from _warehouse.tools.system_health.beads_session_store import (
        append_message,
        close_session,
        create_session,
        resume_session,
    )
    from _warehouse.tools.role_harness_audit import build_report as build_role_harness_report
    from _warehouse.tools.system_health.self_improvement_loop import (
        _read_state,
        review_proposal,
    )


ACTIONS = {
    "approve": "approved-for-conversion",
    "reject": "rejected",
    "merge": "merge-candidate",
    "hold": "on-hold",
}
ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe_id(candidate_id: str) -> str:
    if not ID_RE.fullmatch(candidate_id) or Path(candidate_id).name != candidate_id:
        raise ValueError("invalid candidate id")
    return candidate_id


def _candidate_path(pending_dir: Path, candidate_id: str) -> Path:
    candidate_id = _safe_id(candidate_id)
    path = pending_dir / f"{candidate_id}.md"
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"candidate not found: {candidate_id}")
    return path


def _frontmatter_and_body(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return {}, text.strip()
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}, text.strip()
    metadata: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip().strip('"')
    return metadata, "\n".join(lines[end + 1 :]).strip()


def candidate_record(path: Path, include_body: bool = False) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    metadata, body = _frontmatter_and_body(text)
    record = {
        "id": path.stem,
        "filename": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "type": metadata.get("type", "unknown"),
        "date": metadata.get("date", "unknown"),
        "source_queue": metadata.get("source-queue", "unknown"),
        "source_session": metadata.get("source-session", "unknown"),
        "source_message": metadata.get("source-message", "unknown"),
        "source_role": metadata.get("source-role", "unknown"),
        "source_bead": metadata.get("source-bead", "unknown"),
        "preview": re.sub(r"\s+", " ", body)[:500],
    }
    if include_body:
        record["body"] = body
    return record


def _load_reviews(ledger: Path) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    if not ledger.exists():
        return latest
    for line_number, line in enumerate(ledger.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid review ledger JSON on line {line_number}") from exc
        candidate_id = entry.get("candidate_id")
        if not candidate_id:
            raise ValueError(f"review ledger line {line_number} has no candidate_id")
        latest[candidate_id] = entry
    return latest


def list_candidates(
    pending_dir: Path,
    ledger: Path,
    *,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    reviews = _load_reviews(ledger)
    rows = []
    for path in sorted(pending_dir.glob("harvest-candidate-*.md"), key=lambda item: item.name):
        row = candidate_record(path)
        review = reviews.get(row["id"], {})
        row["status"] = review.get("status", "pending")
        row["reviewer"] = review.get("reviewer")
        row["reviewed_at"] = review.get("reviewed_at")
        row["note"] = review.get("note", "")
        if status and row["status"] != status:
            continue
        rows.append(row)
    return rows[max(0, offset) : max(0, offset) + max(1, min(limit, 500))]


def summarize_reviews(pending_dir: Path, ledger: Path) -> dict[str, int]:
    reviews = _load_reviews(ledger)
    total = len(list(pending_dir.glob("harvest-candidate-*.md")))
    counts = {
        "total": total,
        "pending": 0,
        "approved_for_conversion": 0,
        "rejected": 0,
        "merge_candidate": 0,
        "on_hold": 0,
    }
    for path in pending_dir.glob("harvest-candidate-*.md"):
        status = reviews.get(path.stem, {}).get("status", "pending")
        key = status.replace("-", "_")
        counts[key] = counts.get(key, 0) + 1
    return counts


def _proposal_field(body: str, label: str) -> str:
    """Extract one bounded labelled field from a Stage 05 proposal body."""
    pattern = re.compile(
        rf"(?:^|\n)\s*[-*]\s*\**{re.escape(label)}\**\s*:\s*(.+?)(?=\n\s*[-*]\s*\**[A-Za-z][^:]*\**\s*:|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(body)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def _proposal_actionability(proposal: dict) -> tuple[str, str]:
    status = str(proposal.get("status", "proposed"))
    body = str(proposal.get("body", ""))
    title = str(proposal.get("title", "")).strip()
    generic_markers = (
        "generic placeholder",
        "assign a bounded owner and rerun the relevant acceptance check",
        "deterministic fallback",
    )
    if status == "superseded":
        return "stale/superseded", str(proposal.get("superseded_reason") or "superseded by later evidence")
    if not title or not body or any(marker in f"{title}\n{body}".lower() for marker in generic_markers):
        return "stale/generic-fallback", "title/body is incomplete or was produced by a generic deterministic fallback"
    if status != "proposed":
        return "reviewed", f"proposal is already {status}"
    return "actionable", "explicit finding, action, and evidence are present"


def list_proposals(root: Path, *, status: str | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
    """Project the self-improvement queue from canonical Beads lifecycle events."""
    state = _read_state(root.resolve())
    rows = []
    for proposal in sorted(state.get("proposals", {}).values(), key=lambda item: (str(item.get("status", "")), str(item.get("id", "")))):
        actionability, explanation = _proposal_actionability(proposal)
        if status and str(proposal.get("status")) != status:
            continue
        body = str(proposal.get("body", ""))
        row = {
            "id": str(proposal.get("id", "")),
            "title": str(proposal.get("title", "")) or "Untitled canonical proposal",
            "finding": _proposal_field(body, "Finding"),
            "action": _proposal_field(body, "Action"),
            "source": str(proposal.get("source", "")),
            "evidence": _proposal_field(body, "Evidence"),
            "risk": _proposal_field(body, "Risk"),
            "benefit": _proposal_field(body, "Benefit"),
            "required_approval": _proposal_field(body, "Guardian approval"),
            "status": str(proposal.get("status", "proposed")),
            "reviewer": proposal.get("reviewer"),
            "reviewed_at": proposal.get("reviewed_at"),
            "superseded_reason": proposal.get("superseded_reason"),
            "superseded_by_evidence": proposal.get("superseded_by_evidence"),
            "body": body,
            "actionability": actionability,
            "actionability_explanation": explanation,
        }
        rows.append(row)
    safe_limit = max(1, min(int(limit), 500))
    return rows[max(0, int(offset)):max(0, int(offset)) + safe_limit]


def review_proposal_action(root: Path, proposal_id: str, action: str, reviewer: str) -> dict:
    if action not in {"approve", "reject"}:
        raise ValueError("proposal action must be approve or reject")
    rows = list_proposals(root)
    current = next((row for row in rows if row["id"] == proposal_id), None)
    if current is None:
        raise KeyError(f"unknown proposal: {proposal_id}")
    requested = "approved" if action == "approve" else "rejected"
    if current["status"] == requested:
        return {**current, "duplicate": True}
    if current["status"] in {"approved", "rejected", "superseded", "applied"}:
        raise ValueError(f"proposal already reviewed as {current['status']}; conflicting action requires a new proposal")
    result = review_proposal(root.resolve(), proposal_id, reviewer, approved=action == "approve")
    return {**next(row for row in list_proposals(root) if row["id"] == proposal_id), "duplicate": False}


def certification_records(root: Path) -> list[dict]:
    """Return every non-FULL asset without changing its licence state."""
    report = build_role_harness_report()
    rows = []
    for asset in report.get("assets", []):
        if asset.get("licence_state") == "FULL":
            continue
        source_path = str(asset.get("path", "")).replace("\\", "/")
        rows.append({
            "asset_id": asset.get("asset_id"),
            "asset_type": asset.get("asset_type"),
            "licence_state": asset.get("licence_state"),
            "missing_controls": asset.get("missing_controls", []),
            "source_path": source_path,
            "source_href": "/api/certifications/source?path=" + quote(source_path),
            "audit_evidence": {
                "command": "python _warehouse/tools/role_harness_audit.py --json",
                "audit_path": "_warehouse/tools/role_harness_audit.py",
                "readiness_score": asset.get("readiness_score"),
            },
            "ratification_required": "Guardian ratification of this role/avatar pair, recorded in the canonical role-harness evidence, then rerun the audit.",
        })
    return rows


def _review_identity(record: dict, action: str, reviewer: str, note: str) -> str:
    identity = {
        "candidate_id": record["id"],
        "candidate_sha256": record["sha256"],
        "action": action,
        "reviewer": reviewer,
        "note": note,
    }
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode("utf-8")).hexdigest()[:32]


def _record_review_bead(
    beads_root: Path,
    record: dict,
    action: str,
    reviewer: str,
    note: str,
    review_id: str,
) -> dict:
    """Commit a review decision to Beads and return its durable timestamp."""
    session_id = f"harvest-review-{review_id}"
    event = {
        "event_type": "harvest_candidate_reviewed",
        "review_id": review_id,
        "candidate_id": record["id"],
        "candidate_sha256": record["sha256"],
        "candidate_path": str(record.get("filename", "")),
        "action": action,
        "status": ACTIONS[action],
        "reviewer": reviewer,
        "note": note,
    }
    serialized = json.dumps(event, ensure_ascii=False, sort_keys=True)
    try:
        session = resume_session(beads_root, session_id)
    except FileNotFoundError:
        create_session(
            beads_root,
            session_id,
            "harvest-review",
            reviewer,
            max_messages=2,
            max_message_chars=100_000,
        )
        message = append_message(beads_root, session_id, "reviewer", serialized)
        close_session(beads_root, session_id, "completed")
        return {**event, "reviewed_at": message["created_at"]}

    matching = [message for message in session["messages"] if message.get("content") == serialized]
    if matching:
        if session["status"] == "active":
            close_session(beads_root, session_id, "completed")
        return {**event, "reviewed_at": matching[0].get("created_at", utc_now())}
    if session["status"] != "active":
        raise RuntimeError(f"review Beads session is closed with another payload: {session_id}")
    message = append_message(beads_root, session_id, "reviewer", serialized)
    close_session(beads_root, session_id, "completed")
    return {**event, "reviewed_at": message["created_at"]}


def review_candidate(
    pending_dir: Path,
    ledger: Path,
    candidate_id: str,
    action: str,
    reviewer: str,
    note: str = "",
    *,
    expected_sha256: str | None = None,
    beads_root: Path | None = None,
) -> dict:
    if action not in ACTIONS:
        raise ValueError(f"action must be one of: {', '.join(sorted(ACTIONS))}")
    reviewer = reviewer.strip()
    if not reviewer:
        raise ValueError("reviewer is required")
    if beads_root is None:
        raise PermissionError("harvest review requires an explicit canonical Beads root")
    path = _candidate_path(pending_dir, candidate_id)
    record = candidate_record(path)
    if expected_sha256 and expected_sha256 != record["sha256"]:
        raise ValueError("candidate changed since it was listed; refresh before reviewing")
    note = note.strip()
    review_id = _review_identity(record, action, reviewer, note)
    existing_reviews = _load_reviews(ledger)
    existing_entry = existing_reviews.get(record["id"])
    if existing_entry and existing_entry.get("review_id") == review_id:
        return {**record, **existing_entry}
    event = _record_review_bead(
        beads_root.resolve(), record, action, reviewer, note, review_id
    )
    entry = {
        "candidate_id": record["id"],
        "candidate_sha256": record["sha256"],
        "action": action,
        "status": ACTIONS[action],
        "reviewer": reviewer,
        "note": note,
        "review_id": review_id,
        "reviewed_at": event["reviewed_at"],
    }
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return {**record, **entry}


class HarvestReviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, pending_dir: Path, ledger: Path, beads_root: Path, **kwargs):
        self.pending_dir = pending_dir
        self.ledger = ledger
        self.beads_root = beads_root
        super().__init__(*args, **kwargs)

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            self.respond_json({"ok": True, **summarize_reviews(self.pending_dir, self.ledger)})
            return
        if parsed.path == "/api/candidates":
            query = parse_qs(parsed.query)
            status = query.get("status", [None])[0]
            limit = int(query.get("limit", [100])[0])
            offset = int(query.get("offset", [0])[0])
            self.respond_json({"ok": True, "items": list_candidates(
                self.pending_dir, self.ledger, status=status, limit=limit, offset=offset
            )})
            return
        if parsed.path == "/api/proposals":
            query = parse_qs(parsed.query)
            status = query.get("status", [None])[0]
            limit = int(query.get("limit", [100])[0])
            offset = int(query.get("offset", [0])[0])
            items = list_proposals(self.beads_root, status=status, limit=limit, offset=offset)
            all_items = list_proposals(self.beads_root, status=status, limit=500, offset=0)
            self.respond_json({"ok": True, "total": len(all_items), "items": items})
            return
        if parsed.path == "/api/certifications":
            items = certification_records(self.beads_root)
            self.respond_json({"ok": True, "total": len(items), "items": items})
            return
        if parsed.path == "/api/certifications/source":
            query = parse_qs(parsed.query)
            relative = unquote(query.get("path", [""])[0]).replace("\\", "/")
            root = self.beads_root.resolve()
            path = (root / relative).resolve()
            if root not in path.parents or not path.is_file():
                self.respond_json({"ok": False, "error": "source asset not found"}, HTTPStatus.NOT_FOUND)
                return
            body = path.read_text(encoding="utf-8", errors="replace").encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        prefix = "/api/candidates/"
        if parsed.path.startswith(prefix):
            try:
                record = candidate_record(_candidate_path(self.pending_dir, parsed.path[len(prefix):]), include_body=True)
            except (FileNotFoundError, ValueError) as exc:
                self.respond_json({"ok": False, "error": str(exc)}, HTTPStatus.NOT_FOUND)
                return
            self.respond_json({"ok": True, "item": record})
            return
        return super().do_GET()

    def do_POST(self):  # noqa: N802
        if urlparse(self.path).path not in {"/api/review", "/api/proposal-review"}:
            self.respond_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if urlparse(self.path).path == "/api/proposal-review":
                result = review_proposal_action(
                    self.beads_root,
                    str(payload.get("proposal_id", "")),
                    str(payload.get("action", "")),
                    str(payload.get("reviewer", "")),
                )
            else:
                result = review_candidate(
                    self.pending_dir,
                    self.ledger,
                    str(payload.get("candidate_id", "")),
                    str(payload.get("action", "")),
                    str(payload.get("reviewer", "")),
                    str(payload.get("note", "")),
                    expected_sha256=payload.get("expected_sha256"),
                    beads_root=self.beads_root,
                )
        except (FileNotFoundError, ValueError, KeyError, json.JSONDecodeError) as exc:
            self.respond_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self.respond_json({"ok": True, "item": result})

    def log_message(self, format, *args):  # noqa: A002, N802
        return

    def respond_json(self, payload, status=HTTPStatus.OK):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the local harvest review console")
    parser.add_argument("--pending-dir", required=True, type=Path)
    parser.add_argument("--ledger", type=Path, default=None)
    parser.add_argument("--beads-root", required=True, type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8770)
    args = parser.parse_args()
    pending_dir = args.pending_dir.resolve()
    if not pending_dir.is_dir():
        print(f"Pending directory not found: {pending_dir}")
        return 1
    ledger = (args.ledger or pending_dir.parent / "harvest_review.jsonl").resolve()
    ui_dir = Path(__file__).with_name("harvest_review_ui")

    def handler(*handler_args, **handler_kwargs):
        return HarvestReviewHandler(
            *handler_args,
            directory=str(ui_dir),
            pending_dir=pending_dir,
            ledger=ledger,
            beads_root=args.beads_root.resolve(),
            **handler_kwargs,
        )

    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Harvest review console: http://{args.host}:{args.port}")
    print(f"Pending candidates: {pending_dir}")
    print(f"Review ledger: {ledger}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
