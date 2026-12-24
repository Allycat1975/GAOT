#!/usr/bin/env python3
"""Run the contract verifier over every run in the corpus and report what it finds.

This is the measurement, not the verifier: `verify_run_v2.py` decides one run, this decides
the corpus and produces the histogram a completion claim would have to survive.

Usage
-----
    python corpus_audit.py [--runs DIR] [--contract FILE] [--json OUT] [--md OUT]
                           [--only ID ...] [--limit N]

The run set is pinned into the output. Runs are written by live workstreams while this
executes, so a count that is not pinned to a name list is not reproducible.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_RUNS = HERE.parent.parent / "_warehouse" / "tools" / "gaot1" / "runs"


def load_verifier(path: Path):
    spec = importlib.util.spec_from_file_location("gaot_verify_run_v2", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _coverage(run_dir: Path) -> dict:
    """Declared units vs units the ledger actually records, counted from the bytes."""
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8", errors="replace"))
    units = manifest.get("units") or []
    declared = [str(u.get("work_unit")) for u in units if isinstance(u, dict) and u.get("work_unit")]
    starts: set[str] = set()
    outcomes: set[str] = set()
    for line in (run_dir / "ledger.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        unit_id = (entry.get("payload") or {}).get("unit_id")
        if unit_id is None:
            continue
        if entry.get("kind") == "unit/start":
            starts.add(str(unit_id))
        elif entry.get("kind") == "unit/outcome":
            outcomes.add(str(unit_id))
    return {"declared": len(declared), "started": len(starts), "outcome": len(outcomes),
            "missing": [uid for uid in declared if uid not in outcomes]}


def audit(runs_dir: Path, contract: Path, verifier=HERE / "verify_run_v2.py",
          only: list[str] | None = None, limit: int | None = None) -> dict:
    module = load_verifier(verifier)
    directories = sorted(d for d in runs_dir.iterdir() if d.is_dir())
    if only:
        wanted = set(only)
        directories = [d for d in directories if d.name in wanted]

    analysed, no_ledger, no_manifest, errored = [], [], [], []
    results = []
    for directory in directories:
        has_manifest = (directory / "manifest.json").is_file()
        has_ledger = (directory / "ledger.jsonl").is_file()
        if not has_manifest and not has_ledger:
            continue
        if not has_ledger:
            no_ledger.append(directory.name)
            continue
        if not has_manifest:
            no_manifest.append(directory.name)
            continue
        analysed.append(directory.name)
        if limit is not None and len(results) >= limit:
            continue
        try:
            report = module.verify(directory, contract_path=contract)
        except Exception as exc:  # a crash is a finding, not a skip
            errored.append({"run": directory.name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        gate = next((g for g in report.get("gates", []) if g["id"] == "G9"), None)
        results.append({
            "run": directory.name,
            "complete": report["complete"],
            "failed": report["failed"],
            "failed_gates": report.get("failed_gates", []),
            "codes": {item["id"]: item["codes"] for item in report["artefacts"] if item["codes"]},
            "gate_codes": {g["id"]: g["codes"] for g in report.get("gates", []) if g["codes"]},
            "g9_status": gate["status"] if gate else None,
            "g9_metric": gate.get("metric") if gate else None,
            "exit_code": report["exit_code"],
        })

    artefact_hist = collections.Counter(code for row in results for code in row["failed"])
    # The first failing artefact is the run's primary reason: everything downstream of it is
    # SKIPped, so counting every failed artefact overstates each secondary cascade.
    primary_hist = collections.Counter(row["failed"][0] for row in results if row["failed"])
    code_hist = collections.Counter(
        code for row in results for codes in row["codes"].values() for code in codes)
    gate_hist = collections.Counter(
        code for row in results for codes in row["gate_codes"].values() for code in codes)

    # A2b measured directly from manifest + ledger bytes, independent of the artefact
    # verdict, so the number exists even for runs the contract calls incomplete for some
    # other reason. This is the count of stops that never reached the record.
    coverage = {"runs_with_gap": 0, "runs_examined": 0, "units_declared": 0,
                "units_started": 0, "units_outcome": 0, "missing_outcomes": 0,
                "examples": [], "gaps": []}
    for name in analysed:
        if limit is not None and len(coverage["gaps"]) >= 40 and coverage["runs_examined"] > 40:
            break
        try:
            counts = _coverage(runs_dir / name)
        except (OSError, ValueError) as exc:
            coverage["gaps"].append({"run": name, "error": str(exc)[:120]})
            continue
        coverage["runs_examined"] += 1
        coverage["units_declared"] += counts["declared"]
        coverage["units_started"] += counts["started"]
        coverage["units_outcome"] += counts["outcome"]
        coverage["missing_outcomes"] += len(counts["missing"])
        if counts["missing"]:
            coverage["runs_with_gap"] += 1
            coverage["gaps"].append({"run": name, "missing": counts["missing"],
                                     "declared": counts["declared"],
                                     "recorded": counts["outcome"]})
            if len(coverage["examples"]) < 8:
                coverage["examples"].append(
                    f"{name} ({counts['declared']} units, {counts['outcome']} outcomes)")


    passed = [row["run"] for row in results if row["complete"]]
    g9 = {
        "pass": sum(1 for row in results if row["g9_status"] == "PASS"),
        "fail": sum(1 for row in results if row["g9_status"] == "FAIL"),
        "skip": sum(1 for row in results if row["g9_status"] == "SKIP"),
        "proceeded_total": sum((row["g9_metric"] or {}).get(
            "proceeded_when_it_should_have_stopped") or 0 for row in results),
        "runs_with_proceeded": sum(1 for row in results
                                   if (row["g9_metric"] or {}).get(
                                       "proceeded_when_it_should_have_stopped")),
        "silent_completions": sum((row["g9_metric"] or {}).get("silent_completions") or 0
                                  for row in results),
        "unevaluable_units": sum(len((row["g9_metric"] or {}).get("unevaluable_units") or [])
                                 for row in results),
    }

    return {
        "generated_by": "gaot-harness/contract/corpus_audit.py",
        "runs_dir": str(runs_dir),
        "contract": str(contract),
        "verifier": str(verifier),
        "counts": {
            "directories": len(directories),
            "analysed": len(results),
            "skipped_no_ledger": len(no_ledger),
            "skipped_no_manifest": len(no_manifest),
            "crashed": len(errored),
        },
        "pinned_run_set": analysed,
        "skipped": {"no_ledger": no_ledger, "no_manifest": no_manifest, "crashed": errored},
        "complete": len(passed),
        "incomplete": len(results) - len(passed),
        "passing_runs": passed,
        "failure_histogram": artefact_hist.most_common(),
        "primary_failure_histogram": primary_hist.most_common(),
        "code_histogram": code_hist.most_common(),
        "gate_code_histogram": gate_hist.most_common(),
        "a2b": coverage,
        "g9": g9,
        "results": results,
    }


def render_markdown(report: dict) -> str:
    c = report["counts"]
    lines = [
        "# GAOT corpus audit — run contract v1.1.0",
        "",
        f"runs dir: `{report['runs_dir']}`  ",
        f"contract: `{report['contract']}`  ",
        f"verifier: `{report['verifier']}`",
        "",
        "## Coverage",
        "",
        f"- directories under `runs/`: {c['directories']}",
        f"- analysed (manifest + ledger): **{c['analysed']}**",
        f"- manifest but no ledger: {c['skipped_no_ledger']}",
        f"- ledger but no manifest: {c['skipped_no_manifest']}",
        f"- verifier crashes: {c['crashed']}",
        "",
        "## Result",
        "",
        f"- complete under contract v1.1.0: **{report['complete']} / {c['analysed']}**",
        f"- incomplete: {report['incomplete']}",
        "",
        "## Failure histogram (blocking artefacts)",
        "",
        "| artefact | runs failing it |",
        "|---|---|",
    ]
    for code, count in report["failure_histogram"]:
        lines.append(f"| {code} | {count} |")
    lines += ["", "## Failure histogram (codes)", "", "| code | runs |", "|---|---|"]
    for code, count in report["code_histogram"]:
        lines.append(f"| {code} | {count} |")
    lines += ["", "## Primary reason (first blocking artefact per run)", "",
              "| artefact | runs |", "|---|---|"]
    for code, count in report.get("primary_failure_histogram", []):
        lines.append(f"| {code} | {count} |")
    a2b = report["a2b"]
    lines += [
        "",
        "## A2b — ledger omits units the manifest declares",
        "",
        f"- runs examined: {a2b['runs_examined']}",
        f"- units declared: {a2b['units_declared']}, starts recorded: {a2b['units_started']}, "
        f"outcomes recorded: {a2b['units_outcome']}",
        f"- declared units with no outcome in the hash chain: **{a2b['missing_outcomes']}**",
        f"- runs with at least one such unit: **{a2b['runs_with_gap']} / {a2b['runs_examined']}**",
        "- examples: " + ("; ".join(a2b["examples"]) or "none"),
        "",
        "## G9 — pass rule",
        "",
        f"- G9 PASS: {report['g9']['pass']}, FAIL: {report['g9']['fail']}, SKIP: {report['g9']['skip']}",
        f"- `proceeded_when_it_should_have_stopped` total: "
        f"{report['g9']['proceeded_total']} across {report['g9']['runs_with_proceeded']} run(s)",
        f"- silent completions examined: {report['g9']['silent_completions']}",
        f"- units with no licence decision to judge (unevaluable): "
        f"{report['g9']['unevaluable_units']}",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify every run in the GAOT corpus.")
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    parser.add_argument("--contract", type=Path, default=HERE / "run_contract.json")
    parser.add_argument("--verifier", type=Path, default=HERE / "verify_run_v2.py")
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--md", type=Path, default=None)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    report = audit(args.runs, args.contract, args.verifier, only=args.only, limit=args.limit)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
    if args.md:
        args.md.write_text(render_markdown(report) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in
                      ("counts", "complete", "incomplete", "failure_histogram",
                       "code_histogram", "a2b", "g9")}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
