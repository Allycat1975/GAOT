#!/usr/bin/env python3
"""Apply a previously generated local triage recommendation to the Beads-first review ledger."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

try:
    from .harvest_review_server import _load_reviews, review_candidate
except ImportError:
    from harvest_review_server import _load_reviews, review_candidate


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--triage", required=True, type=Path)
    parser.add_argument("--pending-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--beads-root", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    rows = json.loads(args.triage.read_text(encoding="utf-8"))
    reviewer = "Codex-local-triage-under-Guardian-instruction"
    existing = _load_reviews(args.ledger)
    counts = {"approve": 0, "reject": 0, "skipped_same": 0, "conflicts": 0, "errors": 0}
    conflicts: list[dict] = []
    errors: list[dict] = []
    if not args.apply:
        print(json.dumps({"dry_run": True, "total": len(rows), "would_apply": len(rows)}))
        return 0
    for row in rows:
        candidate_id = str(row["candidate_id"])
        action = "approve" if row["decision"] == "approve" else "reject"
        target_status = "approved-for-conversion" if action == "approve" else "rejected"
        prior = existing.get(candidate_id)
        if prior:
            if prior.get("status") == target_status:
                counts["skipped_same"] += 1
            else:
                counts["conflicts"] += 1
                conflicts.append({"candidate_id": candidate_id, "existing": prior.get("status"), "requested": target_status})
            continue
        try:
            review_candidate(
                args.pending_dir,
                args.ledger,
                candidate_id,
                action,
                reviewer,
                f"Local triage: {row['reason']}",
                expected_sha256=row["sha256"],
                beads_root=args.beads_root,
            )
            counts[action] += 1
        except Exception as exc:  # keep the receipt complete; no silent partial success
            counts["errors"] += 1
            errors.append({"candidate_id": candidate_id, "error": str(exc)})
    receipt = {
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "reviewer": reviewer,
        "triage_file": str(args.triage.resolve()),
        "scope": "all 1,077 current harvest candidates; local review only; no export or graph write",
        "counts": counts,
        "conflicts": conflicts,
        "errors": errors,
    }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False))
    return 1 if conflicts or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
