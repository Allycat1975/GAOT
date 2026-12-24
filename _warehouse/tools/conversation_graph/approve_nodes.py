#!/usr/bin/env python3
"""
Legacy graph approval entrypoint.

Directly mutating graph-node status bypassed the review ledger, canonical Beads decision event,
hash-bound source checks, and index reconciliation. It is deliberately retired. Use the local
harvest review console followed by `kg_accept_nodes.py` for the governed path.
"""
from __future__ import annotations
import argparse, datetime, re
from pathlib import Path

FOLDERS = ["decisions", "context", "insights", "methods", "lessons"]

# cluster winner -> [losers to supersede]
SUPERSEDE = {
    "capture-system-silent-degradation": [
        "capture-pipeline-manual-gate-was-single-point-of-failure",
        "capture-system-silently-broken",
        "capture-system-silently-failed-for-weeks",
        "knowledge-capture-was-silently-broken",
        "manual-capture-system-was-failing-silently",
    ],
    "forest-rebrand-ip-access-and-sap-ticker": [
        "forest-full-rebrand-and-fused-design-language",
        "forest-rebrand-fused-design-language",
        "ip-access-forest-rebrand-and-sap-token",
        "ipx-to-sap-token-rename",
    ],
    "pa-paper-fully-cleared-for-arxiv": [
        "p-a-fully-cleared-arxiv-ready",
        "p-a-fully-cleared-not-provisional",
    ],
    "kam-conditional-creativity-validated-and-productized": [
        "conditional-creativity-kam-algo-thread",
        "conditional-creativity-kam-grounding-validated",
    ],
    "never-negate-face-eyes-expression-in-prompts": [
        "ai-image-negation-prompting-backfires",
    ],
    "aria-sino-verified-supplier-programme-commissioned": [
        "aria-sino-china-lemons-market-programme",
    ],
    "video-to-arxiv-critical-path": [
        "endorsement-arxiv-circularity-broken-by-video",
    ],
}
LOSER_TO_WINNER = {loser: win for win, losers in SUPERSEDE.items() for loser in losers}


def set_status(text: str, new_status: str, extra_lines: list[str]) -> str:
    raise PermissionError(
        "direct graph status mutation is retired; use the review-gated Beads-backed acceptance path"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph-dir")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--dry-run", action="store_true")
    ap.parse_args()
    raise SystemExit(
        "approve_nodes.py is retired; use harvest_review_server.py and kg_accept_nodes.py "
        "for Beads-backed review-gated acceptance"
    )


if __name__ == "__main__":
    main()
