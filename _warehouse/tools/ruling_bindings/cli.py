"""Command line for the ruling-bindings check.

    python cli.py check <repo>            # human-readable report
    python cli.py check <repo> --json     # machine-readable report

Exit 1 on any error, 0 otherwise (warnings are printed but do not fail), 2 on
usage errors — so a CI job can wire it up without parsing prose.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

try:  # importable both as a package and as a flat script directory
    from . import check as check_mod
except ImportError:  # pragma: no cover - flat-script path
    import check as check_mod  # type: ignore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ruling-bindings",
        description="Verify that rulings carry their controls and controls carry their rulings.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("check", help="check a repo root")
    run.add_argument("repo", help="repo root to scan")
    run.add_argument("--json", action="store_true", help="emit the report as JSON")
    run.add_argument(
        "--decisions-dir",
        default=None,
        help="override the decision node directory (default: <repo>/_warehouse/knowledge/conversation_graph/decisions)",
    )
    run.add_argument(
        "--exclusions",
        default=None,
        help="bindings_exclusions.json to use (default: the one beside this tool)",
    )
    run.add_argument(
        "--ignore",
        action="append",
        default=None,
        metavar="GLOB",
        help="skip repo-relative paths matching this glob (repeatable); "
        "use for test fixtures that contain the marker form deliberately",
    )
    run.add_argument(
        "--controls",
        default=None,
        help="controls.json inventory to use (default: the one beside this tool, if present)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse already printed the usage error
        return int(exc.code or 0)

    if args.command != "check":  # pragma: no cover - only one command today
        parser.print_usage(sys.stderr)
        return 2

    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"error: not a directory: {repo}", file=sys.stderr)
        return 2

    try:
        report = check_mod.check(
            repo,
            decisions_dir=args.decisions_dir,
            exclusions_path=args.exclusions or check_mod.DEFAULT,
            controls_path=args.controls or check_mod.DEFAULT,
            ignore=args.ignore,
        )
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=False))
    else:
        print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
