#!/usr/bin/env python3
"""JEV command line — ask one decision point, or inspect what is registered.

    python _warehouse/tools/jev/cli.py points
    python _warehouse/tools/jev/cli.py ask role.select --task "review the docs for secrets"
    python _warehouse/tools/jev/cli.py ask gaot.owner_route --task "groups/ip_access" --json
    python _warehouse/tools/jev/cli.py ask skill.select --task "..." --context role=security_auditor

Exit codes: 0 = a recommendation was produced; 2 = refused (the reason is named on stdout);
1 = the registry itself could not be read.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from _warehouse.tools.jev import Registry, RegistryError, classify  # noqa: E402


def _parse_context(pairs: list[str]) -> dict:
    context = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"--context expects key=value, got {pair!r}")
        key, value = pair.split("=", 1)
        if value.lower() in {"true", "false"}:
            context[key] = value.lower() == "true"
        else:
            context[key] = value
    return context


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("points", help="list declared decision points")

    ask = sub.add_parser("ask", help="ask one decision point")
    ask.add_argument("decision_point")
    ask.add_argument("--task", required=True, help="the question in plain language")
    ask.add_argument("--context", nargs="*", default=[], metavar="KEY=VALUE")
    ask.add_argument("--json", action="store_true", help="emit the full decision record")
    ask.add_argument("--record", type=Path, help="also append the record to this JSONL file")

    args = parser.parse_args()
    try:
        registry = Registry()
    except RegistryError as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return 1

    if args.command == "points":
        print(f"policy {registry.policy_version}  classifier {registry.classifier_version}")
        for spec in registry.decision_points():
            weights = ", ".join(f"{k}={v}" for k, v in (spec.get("weights") or {}).items())
            gates = ", ".join(g.get("gate", "?") for g in spec.get("gates") or [])
            print(f"\n{spec['decision_point_id']}")
            print(f"  question : {spec.get('question')}")
            print(f"  source   : {spec.get('candidate_source')}")
            print(f"  gates    : {gates or '(none)'}")
            print(f"  weights  : {weights}")
            if spec.get("min_margin") is not None:
                print(f"  min_margin: {spec['min_margin']} "
                      f"(refuse on low margin: {bool(spec.get('refuse_on_low_margin'))})")
        return 0

    decision = classify(args.decision_point, args.task, _parse_context(args.context),
                        registry=registry)
    if args.record:
        from _warehouse.tools.jev import DecisionLog
        DecisionLog(args.record).append(decision)

    if args.json:
        print(json.dumps(decision.to_dict(), indent=2))
    else:
        print(f"{decision.decision_point}: {decision.recommended or 'REFUSED'}")
        if decision.refused:
            print(f"  reason    : {decision.refusal_reason}")
        print(f"  confidence: {decision.confidence} ({decision.confidence_kind})"
              "  <- top-two margin, not a probability")
        print(f"  versions  : policy {decision.policy_version} / classifier "
              f"{decision.classifier_version}")
        if decision.rejected:
            print(f"  gated out : {len(decision.rejected)}")
            for rejection in decision.rejected[:5]:
                print(f"    - {rejection['candidate']}: {rejection['reason']}")
        if decision.alternatives:
            print("  runners-up:")
            for alternative in decision.alternatives[:3]:
                print(f"    {alternative['rank']}. {alternative['candidate']} "
                      f"({alternative['score']}) — {alternative['reason']}")
    return 0 if decision.ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
