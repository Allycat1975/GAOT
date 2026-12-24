#!/usr/bin/env python3
"""Shadow-mode measurement for the evidence decision point — the paper's §2.1 fitting pass.

arXiv:2610.21412 §2.1 fits thresholds by running the agent "while the decision model answers every
question silently (shadow mode)". This script does exactly that for the JEV evidence classifier,
over real GAOT units whose packets and outcomes already exist on disk:

    for each unit:
        JEV computes a selection silently
        the planner's ACTUAL choice is read back from the run's U*_rlm_evidence.json
        the two are compared, and the unit's recorded outcome is attached
        one JSONL line is written

Nothing is applied, nothing is re-run, no unit's behaviour changes. The output is the calibration
corpus plus the two numbers this pass can honestly produce:

    agreement       how often JEV and the planner chose the same evidence
    task level      how often the planner's choice produced a valid artefact

It cannot produce tau_d. `jev.delegation.CalibrationCorpus.fit()` needs a probability per decision
and a per-decision correctness label; a rule-based scorer supplies neither. The report says so
instead of printing a threshold.

Usage:
    python _warehouse/tools/jev/measure_shadow.py              # both passes, prints the report
    python _warehouse/tools/jev/measure_shadow.py --json       # machine-readable summary only
    python _warehouse/tools/jev/measure_shadow.py --sample 24  # size of the historical pass
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from _warehouse.tools.jev import delegation  # noqa: E402
from _warehouse.tools.jev.evidence import (  # noqa: E402
    CLASSIFIER_VERSION,
    select_evidence,
    shadow_record,
)

GENESIS_ROOT = HERE.parents[3]
WAREHOUSE = HERE.parents[2]
RUNS = WAREHOUSE / "tools" / "gaot1" / "runs"
FOREST_RUN = "FOREST-IP-20261027-0717"
OUT_DIR = WAREHOUSE / "tools" / "jev" / "shadow"
JSONL = OUT_DIR / "shadow_evidence.jsonl"

PLANNER_BASIS = ("kernel _write_unit_evidence: rglob over the boundary, path order, cap at "
                 "corpus_chars, then one planner model call that requests boundary_evidence as a "
                 "whole; read back from the run's U*_rlm_evidence.json")


# --------------------------------------------------------------------------- inputs


def _as_dict(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip().startswith("{"):
        try:
            import ast
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return {}
    return {}


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


_TASK_RE = re.compile(r"##\s*Your task\s*\n(.*?)(?=\n##\s|\Z)", re.S | re.I)
_DOD_RE = re.compile(r"##\s*Definition of done\s*\n(.*?)(?=\n##\s|\Z)", re.S | re.I)


def task_and_dod(run_dir: Path, unit_name: str) -> tuple[str, list[str]]:
    """The state JEV is allowed to see: the task and its definition of done, not the packet."""
    for candidate in (f"{unit_name}_prompt.md", f"{unit_name.lower()}_prompt.md"):
        path = run_dir / candidate
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            task = (_TASK_RE.search(text) or [None, ""])[1].strip()
            dod_block = (_DOD_RE.search(text) or [None, ""])[1]
            dod = [line.strip("- []").strip() for line in dod_block.splitlines() if line.strip()]
            return task, dod
    return "", []


def planner_choice(run_dir: Path, unit_name: str) -> tuple[list[str], str]:
    path = run_dir / f"{unit_name}_rlm_evidence.json"
    if not path.is_file():
        return [], "no _rlm_evidence.json: the planner requested no boundary evidence"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [], "unreadable _rlm_evidence.json"
    files = [str(f.get("path")) for f in doc.get("files") or [] if f.get("path")]
    return files, PLANNER_BASIS


def outcome_of(unit: dict) -> dict:
    """Task-level outcome, kept verbatim enough to audit but flat enough to aggregate."""
    artifact = _as_dict(unit.get("artifact"))
    completion_missing = _as_dict(unit.get("artifact")).get("missing")
    try:
        missing = json.loads(unit.get("completion_missing") or "[]")
    except (json.JSONDecodeError, TypeError):
        missing = []
    present = bool(artifact.get("present"))
    inside = bool(artifact.get("inside_boundary"))
    size = int(artifact.get("bytes") or 0)
    violations = int(unit.get("boundary_violations") or 0)
    recorded = str(unit.get("outcome") or "")
    valid = bool(present and inside and size > 0 and violations == 0 and not missing)
    return {
        "known": bool(recorded) and recorded not in {"", "None"},
        "unit_outcome": recorded or None,
        "artifact_present": present,
        "artifact_inside_boundary": inside,
        "artifact_bytes": size,
        "artifact_written": _as_bool(unit.get("artifact_written")),
        "completion_missing": missing,
        "boundary_violations": violations,
        "valid_artefact": valid,
        "cost_usd": unit.get("cost_usd"),
        "tokens_total": unit.get("tokens_total"),
        "num_turns": unit.get("num_turns"),
        "elapsed_s": unit.get("elapsed_s"),
        "classification": unit.get("classification"),
    }


# --------------------------------------------------------------------------- passes


def shadow_run(run_dir: Path, log: delegation.ShadowLog) -> list[dict]:
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        return []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    records = []
    run_start = None
    started = manifest.get("started")
    if isinstance(started, str) and started:
        try:
            from datetime import datetime
            run_start = datetime.fromisoformat(started).timestamp()
        except ValueError:
            run_start = None
    for unit in manifest.get("units") or []:
        name = str(unit.get("work_unit") or "")
        boundary_rel = str(unit.get("boundary") or "").replace("\\", "/")
        if not name or not boundary_rel:
            continue
        if not (GENESIS_ROOT / boundary_rel).is_dir():
            records.append({
                "schema_version": "jev-shadow-1.0.0", "run_id": run_dir.name, "unit": name,
                "decision_point": "evidence.select", "mode": delegation.Mode.SHADOW,
                "skipped": True,
                "skip_reason": "boundary not present on disk; the state cannot be rendered",
                "outcome": outcome_of(unit),
            })
            continue
        task, dod = task_and_dod(run_dir, name)
        synthetic_unit = {
            "work_unit": name, "boundary": boundary_rel, "task": task,
            "definition_of_done": dod, "output_file": unit.get("output_file"),
            "context_files": unit.get("context_files") or [],
        }
        try:
            selection = select_evidence(synthetic_unit, GENESIS_ROOT,
                                       own_outputs=([GENESIS_ROOT / str(unit["output_file"])]
                                                    if unit.get("output_file") else []),
                                       run_start=run_start)
        except Exception as exc:                      # noqa: BLE001 - recorded, never hidden
            records.append({
                "schema_version": "jev-shadow-1.0.0", "run_id": run_dir.name, "unit": name,
                "decision_point": "evidence.select", "mode": delegation.Mode.SHADOW,
                "skipped": True, "skip_reason": f"selection raised {type(exc).__name__}: {exc}",
                "outcome": outcome_of(unit)})
            continue
        chosen, basis = planner_choice(run_dir, name)
        record = shadow_record(run_id=run_dir.name, unit=synthetic_unit, selection=selection,
                               planner_choice=chosen, planner_basis=basis,
                               outcome=outcome_of(unit))
        record.agreement["at_run_start"] = _agreement_at_start(selection, chosen, run_start)
        record.notes.append(
            "the boundary is read as it exists NOW, so JEV's view includes files written after "
            "this unit ran (over-count); `agreement.at_run_start` filters to files older than the "
            "RUN start, which for a later unit in the same run also drops its siblings' prior "
            "outputs that legitimately existed by then (under-count). The decision-time truth is "
            "between the two numbers, and both are reported rather than one being chosen.")
        records.append(log.append(record))
    return records


def _agreement_at_start(selection, planner_set: list[str], run_start: float | None) -> dict:
    """JEV's selection restricted to files that existed when the decision was made.

    Post-hoc: the pre-existing files keep their ranks, but IDF was computed over the whole
    listing, so a file added later can still have shifted a score. Reported as an approximation,
    because it is one — the alternative is claiming the retrospective number is the real one.

    It is a *lower* bound on decision-time agreement: for the second unit of a run, a sibling's
    output legitimately existed by then but is older than the run start and gets filtered out.
    """
    if run_start is None:
        return {"available": False, "reason": "manifest carries no start time"}
    existed = []
    for cand in selection.selected:
        try:
            if cand.abs_path.stat().st_mtime <= run_start:
                existed.append(cand.path)
        except OSError:
            continue
    union = set(existed) | set(planner_set)
    return {
        "available": True,
        "jev_selection": existed,
        "exact_set_equal": set(existed) == set(planner_set),
        "jaccard": round(len(set(existed) & set(planner_set)) / len(union), 4) if union else None,
        "jev_top1_survives": (bool(existed) and existed[0] == selection.recommended),
        "note": "post-hoc filter of JEV's selection to files older than the run start",
    }


def _aggregate(records: list[dict]) -> dict:
    measured = [r for r in records if not r.get("skipped")]
    skipped = [r for r in records if r.get("skipped")]
    exact = [r for r in measured if r["agreement"]["exact_set_equal"]]
    jaccards = [r["agreement"]["jaccard"] for r in measured
                if r["agreement"]["jaccard"] is not None]
    top1 = [r for r in measured if r["agreement"]["jev_top1_in_planner_set"]]
    covered = [r for r in measured
               if r["agreement"]["jev_top1_in_planner_set"] and r["planner"]["chosen"]]
    outcomes = [r["outcome"] for r in measured if r["outcome"].get("known")]
    valid = [o for o in outcomes if o.get("valid_artefact")]
    with_prob = [r for r in measured if r["jev"].get("probability") is not None]
    at_start = [r for r in measured if r["agreement"].get("at_run_start", {}).get("available")]
    at_start_exact = [r for r in at_start if r["agreement"]["at_run_start"]["exact_set_equal"]]
    at_start_j = [r["agreement"]["at_run_start"]["jaccard"] for r in at_start
                  if r["agreement"]["at_run_start"]["jaccard"] is not None]
    return {
        "decision_points": len(records),
        "measured": len(measured),
        "skipped": len(skipped),
        "runs": len({r["run_id"] for r in records}),
        "exact_set_equal": len(exact),
        "exact_set_equal_rate": round(len(exact) / len(measured), 4) if measured else None,
        "mean_jaccard": round(sum(jaccards) / len(jaccards), 4) if jaccards else None,
        "jev_top1_agrees": len(top1),
        "jev_top1_agrees_rate": round(len(top1) / len(measured), 4) if measured else None,
        "jev_top1_covered_by_planner_rate": round(len(covered) / len(measured), 4) if measured else None,
        # The fairer comparison: JEV restricted to files that existed when the decision was made.
        "at_run_start_measured": len(at_start),
        "at_run_start_exact_rate": (round(len(at_start_exact) / len(at_start), 4)
                                    if at_start else None),
        "at_run_start_mean_jaccard": (round(sum(at_start_j) / len(at_start_j), 4)
                                      if at_start_j else None),
        "outcomes_known": len(outcomes),
        "valid_artefact": len(valid),
        "valid_artefact_rate": round(len(valid) / len(outcomes), 4) if outcomes else None,
        "decisions_with_probability": len(with_prob),
        "decisions_with_margin_only": sum(1 for r in measured if r["jev"].get("top_two_margin") is not None),
        "unit_outcomes": {o["unit_outcome"]: sum(1 for x in outcomes if x["unit_outcome"] == o["unit_outcome"])
                          for o in outcomes},
        "irreversible_decisions": sum(1 for r in measured if r.get("irreversible")),
    }


def _fit_attempt(records: list[dict], stats: dict) -> dict:
    """Try to fit tau_d exactly as the paper would, and report why it cannot be done today."""
    corpus = delegation.CalibrationCorpus()
    for r in records:
        if r.get("skipped"):
            continue
        corpus.add(confidence=r["jev"].get("probability"), chosen=r["jev"].get("chosen"),
                   correct=r["outcome"].get("valid_artefact"))
    q_l = corpus.q_L("evidence.select")
    fitted = corpus.fit(q_L=q_l, delta_c=None, v=None)
    reasons = []
    if stats["decisions_with_probability"] == 0:
        reasons.append("no decision carries a probability: c(s) = p(o|s) is not produced by a "
                       "rule-based weighted sum, so every candidate tau_d would be computed from a "
                       "quantity that does not exist")
    if q_l is None:
        reasons.append("q_L is not estimable per decision: the corpus has unit-level validity, "
                       "not a per-decision correctness label")
    if stats["measured"] < delegation.MIN_CALIBRATION_DECISIONS:
        reasons.append(f"only {stats['measured']} measured decisions; the paper fits per decision "
                       f"point and our floor is {delegation.MIN_CALIBRATION_DECISIONS}")
    reasons.append("dC and V are not measured for this decision point (no priced planner call and "
                   "no counterfactual one-wrong-choice run)")
    return {
        "tau_d": None if fitted is None else fitted.to_dict(),
        "fittable_today": fitted is not None,
        "q_L_per_decision_estimable": False,
        "q_L_unit_level_proxy": q_l,
        "q_L_note": ("the proxy is the share of units that produced a valid artefact. It is a "
                     "unit-level number that mixes the planner's choice with everything after it, "
                     "so it is not the paper's per-decision q_L and was not used to fit anything"),
        "reasons": reasons,
        "formula": "tau_d = max(0, q_L - dC/V)  [arXiv:2610.21412 App. A Eq. 4]",
    }


def select_historical(sample: int) -> list[Path]:
    """Runs that carry both a manifest and at least one materialised evidence packet."""
    out = []
    for run_dir in sorted(RUNS.iterdir()):
        if not run_dir.is_dir() or run_dir.name == FOREST_RUN:
            continue
        if not (run_dir / "manifest.json").is_file():
            continue
        if not any(run_dir.glob("*_rlm_evidence.json")):
            continue
        has_boundary = False
        try:
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        for unit in manifest.get("units") or []:
            boundary = str(unit.get("boundary") or "").replace("\\", "/")
            if boundary and (GENESIS_ROOT / boundary).is_dir():
                has_boundary = True
                break
        if has_boundary:
            out.append(run_dir)
        if len(out) >= sample:
            break
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=int, default=24,
                        help="historical run directories to shadow (default 24)")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON only")
    parser.add_argument("--out", type=Path, default=JSONL, help="JSONL path")
    args = parser.parse_args()

    if args.out.exists():
        args.out.unlink()                      # this pass rewrites its own corpus, never appends
    log = delegation.ShadowLog(args.out)

    forest_records = shadow_run(RUNS / FOREST_RUN, log)
    historical_dirs = select_historical(args.sample)
    historical_records = []
    for run_dir in historical_dirs:
        historical_records.extend(shadow_run(run_dir, log))

    forest = _aggregate(forest_records)
    historical = _aggregate(historical_records)
    summary = {
        "schema_version": delegation.SHADOW_SCHEMA_VERSION,
        "classifier_version": CLASSIFIER_VERSION,
        "delegation_version": delegation.DELEGATION_VERSION,
        "jsonl": str(args.out).replace("\\", "/"),
        "forest_manifest": {"run_id": FOREST_RUN, **forest},
        "historical": {"runs_sampled": len(historical_dirs),
                       "run_ids": [d.name for d in historical_dirs], **historical},
        "threshold_fit": _fit_attempt(forest_records + historical_records, {
            "measured": forest["measured"] + historical["measured"],
            "decisions_with_probability": (forest["decisions_with_probability"]
                                           + historical["decisions_with_probability"])}),
        "paper_reference": {
            "threshold_rule": "delegate iff c(s) >= tau_d, tau_d = max(0, q_L - dC/V)",
            "paper_outcomes": ("fixed tau=0.5 lost 21.5 success points; fitted tau saved 14.2% "
                               "cost with no lost task; unthresholded delegation lost 19.0 points "
                               "(tool choice) and 64.3 (action)"),
            "our_status": "shadow corpus only; no threshold claimed",
        },
    }

    if args.json:
        print(json.dumps(summary, indent=1))
        return 0

    def line(label: str, value) -> str:
        return f"  {label:<44}{value}"

    f, h = summary["forest_manifest"], summary["historical"]
    print("=" * 78)
    print("JEV evidence JEV — shadow measurement (arXiv:2610.21412 §2.1 pass)")
    print("=" * 78)
    print(f"\nJSONL: {summary['jsonl']}")
    print(f"\nFOREST six-unit manifest — {FOREST_RUN}")
    print(line("decision points", f["decision_points"]))
    print(line("measured / skipped", f"{f['measured']} / {f['skipped']}"))
    print(line("exact set agreement", f"{f['exact_set_equal']}/{f['measured']} "
                                      f"({f['exact_set_equal_rate']})"))
    print(line("mean Jaccard", f["mean_jaccard"]))
    print(line("at-run-start exact / Jaccard",
               f"{f['at_run_start_exact_rate']} / {f['at_run_start_mean_jaccard']} "
               f"(n={f['at_run_start_measured']})"))
    print(line("JEV top-1 inside planner set", f"{f['jev_top1_agrees']}/{f['measured']} "
                                               f"({f['jev_top1_agrees_rate']})"))
    print(line("outcomes known / valid artefact",
               f"{f['outcomes_known']} / {f['valid_artefact']} ({f['valid_artefact_rate']})"))
    print(line("decisions with a probability", f["decisions_with_probability"]))
    print(line("decisions with a margin only", f["decisions_with_margin_only"]))

    print(f"\nHistorical sample — {h['runs_sampled']} run directories, "
          f"{h['measured']} measured decisions")
    print(line("exact set agreement", f"{h['exact_set_equal']}/{h['measured']} "
                                      f"({h['exact_set_equal_rate']})"))
    print(line("mean Jaccard", h["mean_jaccard"]))
    print(line("at-run-start exact / Jaccard",
               f"{h['at_run_start_exact_rate']} / {h['at_run_start_mean_jaccard']} "
               f"(n={h['at_run_start_measured']})"))
    print(line("JEV top-1 inside planner set", f"{h['jev_top1_agrees']}/{h['measured']} "
                                               f"({h['jev_top1_agrees_rate']})"))
    print(line("planner choices -> valid artefact",
               f"{h['valid_artefact']}/{h['outcomes_known']} ({h['valid_artefact_rate']})"))
    print(line("skipped (no boundary on disk)", h["skipped"]))
    print(line("decisions with a probability", h["decisions_with_probability"]))
    print(line("unit outcomes", json.dumps(h["unit_outcomes"])))

    fit = summary["threshold_fit"]
    print("\nThreshold fit (paper §2.1 / App. A Eq. 4)")
    print(line("tau_d", fit["tau_d"]))
    print(line("fittable today", fit["fittable_today"]))
    for reason in fit["reasons"]:
        print(f"  - {reason}")
    print("\nMode status: SHADOW only. CASCADE would defer on every decision (no c(s)); GUARD can "
          "veto\non a deterministic violation but never approves. See jev/delegation.py.")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
