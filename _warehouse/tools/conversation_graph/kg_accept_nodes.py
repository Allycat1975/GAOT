#!/usr/bin/env python3
"""Review-gated, no-delete promotion of pending graph candidates.

The original implementation treated acceptance as a move and unlinked the source. That violated
Genesis' append-only evidence policy and made replay/audit impossible. This version preserves every
pending source, records an idempotent receipt, and requires an explicit reviewer before copying a
candidate into the graph.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent.parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from _warehouse.tools.system_health.beads_session_store import (
    append_message,
    close_session,
    create_session,
    resume_session,
)


_KG = _REPO / "_warehouse" / "knowledge" / "conversation_graph"
_PENDING = _KG / "harvest_queue" / "pending_nodes"

TYPE_FOLDER = {
    "decision": "decisions",
    "context": "context",
    "insight": "insights",
    "method": "methods",
    "lesson": "lessons",
}

_BAD_RELEVANCE = re.compile(r"guardian-[a-f0-9]+", re.IGNORECASE)
_STATUS_MAP = {
    "approved": "resolved",
    "pending": "pending-approval",
    "complete": "resolved",
    "completed": "resolved",
    "done": "resolved",
    "open": "active",
}


def normalise(content: str) -> str:
    """Fix known generated frontmatter quirks without changing the source file."""
    content = _BAD_RELEVANCE.sub("", content)
    content = re.sub(r"\[,\s*", "[", content)
    content = re.sub(r",\s*\]", "]", content)
    content = re.sub(r"\[\s*\]", "[ceo-genesis-holdings]", content)

    def fix_status(match: re.Match[str]) -> str:
        value = match.group(1).strip()
        return "status: " + _STATUS_MAP.get(value, value)

    return re.sub(r"^status:\s*(.+)$", fix_status, content, flags=re.MULTILINE)


def _receipt_key(source: Path, content: str) -> str:
    return hashlib.sha256((source.name + "\n" + content).encode("utf-8")).hexdigest()


def _read_receipts(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    receipts: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            value = json.loads(line)
            if value.get("decision") == "approved":
                receipts[str(value["receipt_key"])] = value
        except (ValueError, KeyError):
            continue
    return receipts


def _owner_evidence(content: str) -> str:
    """Retain the source's routing/ownership evidence without inventing an owner."""
    frontmatter = content.split("---", 2)[1] if content.startswith("---") and "---" in content[3:] else ""
    values = {}
    for line in frontmatter.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            values[key.strip()] = value.strip()
    return json.dumps(
        {key: values[key] for key in ("owner", "relevance", "source-queue", "source-bead") if key in values},
        sort_keys=True,
    )


def _reconcile_graph_index(graph_dir: Path, destination: Path) -> Path:
    """Append one accepted-node link and refresh the authoritative node total atomically."""
    index = graph_dir / "CONVERSATION_GRAPH_INDEX.md"
    if not index.is_file():
        raise FileNotFoundError(f"conversation graph index is absent: {index}")
    relative = destination.resolve().relative_to(graph_dir.resolve()).as_posix()
    text = index.read_text(encoding="utf-8", errors="replace")
    if f"({relative})" not in text:
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        text = (
            text.rstrip()
            + f"\n\n## REVIEWED NODE ACCEPTANCE UPDATE - {today}\n\n"
            + f"- [{destination.stem}]({relative})\n"
        )
    total = sum(len(list((graph_dir / folder).glob("*.md"))) for folder in TYPE_FOLDER.values())
    if not re.search(r"(?m)^total_nodes:\s*\d+", text):
        raise ValueError(f"conversation graph index has no total_nodes field: {index}")
    text = re.sub(r"(?m)^total_nodes:\s*\d+", f"total_nodes: {total}", text, count=1)
    temporary = index.with_suffix(index.suffix + ".tmp")
    temporary.write_text(text.rstrip() + "\n", encoding="utf-8")
    temporary.replace(index)
    return index


def _record_acceptance_bead(
    beads_root: Path,
    *,
    receipt_key: str,
    source: Path,
    destination: Path,
    reviewer: str,
    content: str,
    index_path: Path,
) -> None:
    """Persist graph acceptance as a replayable canonical Beads event."""
    session_id = "kg-accept-" + receipt_key[:52]
    event = {
        "event_type": "knowledge_node_accepted",
        "receipt_key": receipt_key,
        "source": str(source.resolve()),
        "destination": str(destination.resolve()),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "destination_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        "reviewer": reviewer.strip(),
        "owner_evidence": _owner_evidence(content),
        "index": str(index_path.resolve()),
        "index_sha256": hashlib.sha256(index_path.read_bytes()).hexdigest(),
    }
    encoded = json.dumps(event, ensure_ascii=False, sort_keys=True)
    try:
        session = resume_session(beads_root, session_id)
    except FileNotFoundError:
        create_session(beads_root, session_id, "knowledge-graph-acceptance", reviewer.strip(), max_messages=2)
        append_message(beads_root, session_id, "system", encoded)
        close_session(beads_root, session_id, "completed")
        return
    matching = [message for message in session["messages"] if message.get("content") == encoded]
    if matching:
        if session["status"] == "active":
            close_session(beads_root, session_id, "completed")
        return
    if session["status"] != "active":
        raise RuntimeError(f"acceptance Beads session {session_id} has a conflicting payload")
    append_message(beads_root, session_id, "system", encoded)
    close_session(beads_root, session_id, "completed")


def _read_review_ledger(path: Path) -> dict[str, dict]:
    """Read the latest hash-bound local review action for each candidate."""
    latest: dict[str, dict] = {}
    if not path.exists():
        return latest
    for line_number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid harvest review ledger on line {line_number}") from exc
        candidate_id = entry.get("candidate_id")
        if candidate_id:
            latest[str(candidate_id)] = entry
    return latest


def promote_nodes(
    pending_dir: Path,
    graph_dir: Path,
    *,
    reviewer: str | None,
    approve: bool,
    review_ledger: Path | None = None,
    beads_root: Path | None = None,
) -> dict[str, object]:
    """Copy reviewed pending nodes into the graph while preserving all source evidence."""
    nodes = sorted(pending_dir.glob("*.md"))
    if not approve or not reviewer or not reviewer.strip():
        return {
            "status": "approval_required",
            "candidates": [node.name for node in nodes],
            "promoted": [],
            "skipped": [],
            "review_required": [],
        }
    if beads_root is None:
        raise PermissionError("approved graph promotion requires an explicit canonical Beads root")
    if beads_root and not (graph_dir / "CONVERSATION_GRAPH_INDEX.md").is_file():
        raise FileNotFoundError(
            f"conversation graph index is absent: {graph_dir / 'CONVERSATION_GRAPH_INDEX.md'}"
        )

    receipt_path = pending_dir / ".acceptance_receipts.jsonl"
    accepted = _read_receipts(receipt_path)
    review_path = (review_ledger or pending_dir.parent / "harvest_review.jsonl").resolve()
    reviews = _read_review_ledger(review_path)
    review_enforced = review_ledger is not None or review_path.exists()
    promoted: list[str] = []
    skipped: list[str] = []
    review_required: list[str] = []
    for source in nodes:
        content = source.read_text(encoding="utf-8", errors="replace")
        receipt_key = _receipt_key(source, content)
        if receipt_key in accepted:
            receipt = accepted[receipt_key]
            if beads_root:
                destination = Path(str(receipt.get("destination", "")))
                if destination.is_file():
                    index_path = _reconcile_graph_index(graph_dir, destination)
                    _record_acceptance_bead(
                        beads_root,
                        receipt_key=receipt_key,
                        source=source,
                        destination=destination,
                        reviewer=str(receipt.get("reviewer", reviewer or "")),
                        content=content,
                        index_path=index_path,
                    )
            skipped.append(source.name)
            continue
        type_match = re.search(r"(?m)^type:\s*(\S+)", content)
        if not type_match or type_match.group(1).lower() not in TYPE_FOLDER:
            skipped.append(source.name)
            continue
        # Deterministic queue/Beads projections must first be reviewed in the local console.
        # The separate --approve graph gate is still required after this eligibility check.
        if review_enforced and re.search(r"(?m)^source-queue:\s*\S+", content):
            current_hash = hashlib.sha256(source.read_bytes()).hexdigest()
            review = reviews.get(source.stem, {})
            if (
                review.get("status") != "approved-for-conversion"
                or review.get("candidate_sha256") != current_hash
            ):
                review_required.append(source.name)
                continue
        folder = graph_dir / TYPE_FOLDER[type_match.group(1).lower()]
        folder.mkdir(parents=True, exist_ok=True)
        destination = folder / source.name
        if destination.exists():
            if destination.read_text(encoding="utf-8", errors="replace") == normalise(content):
                skipped.append(source.name)
                receipt = {
                    "source": str(source),
                    "destination": str(destination),
                    "receipt_key": receipt_key,
                    "decision": "approved",
                    "reviewer": reviewer.strip(),
                    "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                }
                if beads_root:
                    index_path = _reconcile_graph_index(graph_dir, destination)
                    _record_acceptance_bead(
                        beads_root,
                        receipt_key=receipt_key,
                        source=source,
                        destination=destination,
                        reviewer=reviewer.strip(),
                        content=content,
                        index_path=index_path,
                    )
                with receipt_path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(receipt, sort_keys=True) + "\n")
                accepted[receipt_key] = receipt
                continue
            destination = folder / f"{source.stem}-reviewed.md"
        destination.write_text(normalise(content), encoding="utf-8")
        receipt = {
            "source": str(source),
            "destination": str(destination),
            "receipt_key": receipt_key,
            "decision": "approved",
            "reviewer": reviewer.strip(),
            "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        if beads_root:
            index_path = _reconcile_graph_index(graph_dir, destination)
            _record_acceptance_bead(
                beads_root,
                receipt_key=receipt_key,
                source=source,
                destination=destination,
                reviewer=reviewer.strip(),
                content=content,
                index_path=index_path,
            )
        with receipt_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, sort_keys=True) + "\n")
        accepted[receipt_key] = receipt
        promoted.append(source.name)
    return {
        "status": "accepted",
        "candidates": [node.name for node in nodes],
        "promoted": promoted,
        "skipped": skipped,
        "review_required": review_required,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Review-gated, no-delete graph candidate acceptance")
    parser.add_argument("--pending-dir", type=Path, default=_PENDING)
    parser.add_argument("--graph-dir", type=Path, default=_KG)
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--reviewer")
    parser.add_argument("--review-ledger", type=Path)
    args = parser.parse_args()
    result = promote_nodes(
        args.pending_dir,
        args.graph_dir,
        reviewer=args.reviewer,
        approve=args.approve,
        review_ledger=args.review_ledger,
        beads_root=_REPO,
    )
    display = dict(result)
    if display.get("status") == "approval_required":
        candidates = display.pop("candidates", [])
        display["candidate_count"] = len(candidates)
        display["candidate_sample"] = candidates[:20]
    print(json.dumps(display, indent=2))
    return 0 if result["status"] in {"approval_required", "accepted"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
