"""Reviewer-gated, append-only reconciliation of graph index links."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

try:
    from .graph_health import inspect_graph
except ImportError:  # direct `python graph_reconcile.py` execution
    from graph_health import inspect_graph


def plan_reconciliation(root: Path) -> dict:
    report = inspect_graph(root)
    missing = report.get("unindexed", [])
    lines = [
        "",
        "## RECONCILED NODE INVENTORY",
        "",
        "These links were generated deterministically from on-disk node files. Content was not changed.",
        "",
    ]
    for relative in missing:
        label = Path(relative).stem.replace("-", " ")
        lines.append(f"- [{label}]({relative})")
    if missing:
        lines.append("")
    return {"status": report["status"], "unindexed": missing, "append_block": "\n".join(lines) if missing else ""}


def apply_reconciliation(root: Path, *, reviewer: str, approve: bool) -> dict:
    if not approve or not reviewer.strip():
        raise PermissionError("a named reviewer is required to apply graph reconciliation")
    root = root.resolve()
    index = root / "_warehouse/knowledge/conversation_graph/CONVERSATION_GRAPH_INDEX.md"
    if not index.exists():
        raise FileNotFoundError(f"conversation graph index is absent: {index}")
    plan = plan_reconciliation(root)
    if not plan["unindexed"]:
        return {"status": "healthy", "added": []}
    with index.open("a", encoding="utf-8") as handle:
        handle.write(plan["append_block"])
    receipt = index.parent / "index_reconciliation_receipts.jsonl"
    receipt_data = {
        "reviewer": reviewer.strip(),
        "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "added": plan["unindexed"],
    }
    with receipt.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(receipt_data, sort_keys=True) + "\n")
    return {"status": "applied", "added": plan["unindexed"]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Preview or apply graph index reconciliation")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--reviewer")
    args = parser.parse_args()
    if args.apply:
        result = apply_reconciliation(args.root, reviewer=args.reviewer or "", approve=True)
    else:
        result = plan_reconciliation(args.root)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
