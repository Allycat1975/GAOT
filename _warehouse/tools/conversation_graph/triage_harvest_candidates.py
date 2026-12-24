#!/usr/bin/env python3
"""Local-only YES/NO triage for harvest candidates.

This pass never exports content, calls a model, changes candidate files, or writes the review
ledger. It produces an auditable recommendation for each candidate. A later apply step may record
the recommendations after an independent sample check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


TYPES = {"decision", "context", "insight", "lesson"}
SENSITIVE = (
    "password", "private key", "api key", "api_key", "secret key", "secret token", "bearer ",
    "credential", "seed phrase", "mnemonic", "credit card", "social security",
    "ssn", "pbkdf2-hashed passwords",
)
HARD_PROCESS_NOISE = (
    "task-notification", "toolu_", "session limit", "no live background children",
    "api error", "working in the background",
)
REQUEST_START = re.compile(
    r"^(why|what|how|can you|could you|please|should we|do we|do you|would you|"
    r"i would like|i need you|let me|before i)\b",
    re.IGNORECASE,
)
DURABLE = (
    "decision", "approved", "resolved", "confirmed", "ruling", "finding", "evidence",
    "lesson", "root cause", "principle", "constraint", "architecture", "design",
    "result", "verdict", "status", "complete", "built", "deployed", "failed",
    "rejected", "risk", "recommendation", "rule", "definition", "correction",
)


def parse_candidate(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    meta: dict[str, str] = {}
    body = text
    if lines and lines[0].strip() == "---":
        try:
            end = lines.index("---", 1)
        except ValueError:
            end = 0
        if end:
            for line in lines[1:end]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip()] = value.strip()
            body = "\n".join(lines[end + 1:]).strip()
    return meta, body


def triage_candidate(path: Path) -> dict:
    meta, body = parse_candidate(path)
    lower = body.lower()
    candidate_type = meta.get("type", "").lower()
    reasons: list[str] = []
    if candidate_type not in TYPES:
        reasons.append("unknown candidate type")
    if len(body.strip()) < 160:
        reasons.append("too little durable content")
    for marker in SENSITIVE:
        if marker in lower:
            reasons.append(f"sensitive marker: {marker}")
            break
    for marker in HARD_PROCESS_NOISE:
        if marker in lower:
            reasons.append(f"transient/process noise: {marker}")
            break
    durable_hits = sum(1 for marker in DURABLE if marker in lower)
    if REQUEST_START.search(lower) and durable_hits < 2:
        reasons.append("question/request rather than settled knowledge")
    if not reasons and durable_hits == 0:
        reasons.append("no durable knowledge marker")
    decision = "reject" if reasons else "approve"
    raw = path.read_bytes()
    normalized_body = re.sub(r"\W+", " ", lower).strip()
    return {
        "candidate_id": path.stem,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "type": candidate_type,
        "date": meta.get("date", "unknown"),
        "source_session": meta.get("source-session", "unknown"),
        "source_queue": meta.get("source-queue", "unknown"),
        "decision": decision,
        "reason": "; ".join(reasons) if reasons else f"durable content with {durable_hits} knowledge markers",
        "preview": re.sub(r"\s+", " ", body)[:500],
        "body_fingerprint": hashlib.sha256(normalized_body.encode("utf-8")).hexdigest(),
    }


def triage_directory(directory: Path) -> list[dict]:
    rows = [triage_candidate(path) for path in sorted(directory.glob("harvest-candidate-*.md"))]
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["body_fingerprint"], []).append(row)
    for group in groups.values():
        approved = sorted((row for row in group if row["decision"] == "approve"), key=lambda row: (row["date"], row["candidate_id"]))
        if len(approved) <= 1:
            continue
        canonical = approved[0]["candidate_id"]
        for duplicate in approved[1:]:
            duplicate["decision"] = "reject"
            duplicate["reason"] = f"duplicate of {canonical}"
    return rows


def write_report(rows: list[dict], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    counts = {"total": len(rows), "approve": sum(r["decision"] == "approve" for r in rows),
              "reject": sum(r["decision"] == "reject" for r in rows)}
    lines = [
        "# Genesis Harvest Candidate Triage",
        "",
        "Local-only deterministic recommendation; no export, conversion, ledger, or candidate mutation performed.",
        "",
        f"Total: {counts['total']} | YES/approve: {counts['approve']} | NO/reject: {counts['reject']}",
        "",
        "## Decision rule",
        "",
        "Approve only durable, attributable knowledge with a settled result. Reject transient chatter,",
        "requests, task/tool logs, sensitive material, questions, future-only intent, malformed content,",
        "or items without a durable knowledge signal. Rejection does not delete the source candidate.",
        "",
        "## Rejection reasons",
        "",
    ]
    reason_counts: dict[str, int] = {}
    for row in rows:
        reason_counts[row["reason"]] = reason_counts.get(row["reason"], 0) + 1
    for reason, count in sorted(reason_counts.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"- {count}: {reason}")
    lines.extend(["", "## All decisions", "", "| Decision | Candidate | Type | Source queue | Reason |", "|---|---|---|---|---|"])
    for row in rows:
        reason = row["reason"].replace("|", "/")
        lines.append(f"| {row['decision'].upper()} | `{row['candidate_id']}` | {row['type']} | `{row['source_queue']}` | {reason} |")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pending-dir", required=True, type=Path)
    parser.add_argument("--json-output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    rows = triage_directory(args.pending_dir)
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_report(rows, args.report)
    counts = {decision: sum(row["decision"] == decision for row in rows) for decision in ("approve", "reject")}
    print(json.dumps({"total": len(rows), **counts, "report": str(args.report), "json": str(args.json_output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
