"""The bake-off runner: cases x models -> JSONL rows -> one report.

CONTRACT
--------
  * every case is scored by every model, even when it has no answer key — those rows are kept for
    agreement analysis and marked `graded: false` so nobody can average them into an accuracy;
  * a model that cannot run aborts the whole bake-off and writes NOTHING. A half-written results
    file is worse than no file: it looks like a result;
  * one case failing is a row with `error` set, graded wrong if a key exists (the paper's rule:
    a missing, failed or invalid answer counts as wrong);
  * the results file appears atomically. Rows stream to `<out>.partial` and are renamed only on
    success, so a crash or a Ctrl-C leaves no file to mistake for a finished run.

GRADING
-------
    answer_set  the acceptable options (AgentDecisionBench's `acceptable_tools`). Correct when the
                choice, stripped and lowercased, is in the set. Preferred when present, because the
                public benchmark is explicitly multi-accept ("find_user" and "ask_user" can both be
                right at the same state).
    answer_key  a single option id. Correct on exact match.
    neither     `correct: null`, `graded: false` — agreement only.

AGREEMENT (what unkeyed cases are for)
--------------------------------------
Every case may carry `meta.jev_choice` and `meta.planner_choice`. Each row records whether the
model agreed with JEV and whether its choice was in the planner's set, so a model can be compared
to the harness's own behaviour even where no ground truth exists. That is a different question from
accuracy and is reported separately, never blended into it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

try:  # package import
    from ..delegation import assert_delegable  # noqa: F401
    from .metrics import COVERAGE_POINTS, comparison, summarise
    from .protocol import (
        BAKEOFF_VERSION,
        ModelAnswer,
        ModelError,
        ModelUnavailable,
        coerce_answer,
    )
except ImportError:  # direct execution
    for _parent in Path(__file__).resolve().parents:
        if (_parent / "_warehouse" / "tools" / "jev" / "delegation.py").exists():
            sys.path.insert(0, str(_parent))
            break
    from _warehouse.tools.jev.delegation import assert_delegable  # type: ignore  # noqa: F401,E501
    from _warehouse.tools.jev.bakeoff.metrics import (  # type: ignore[no-redef]
        COVERAGE_POINTS,
        comparison,
        summarise,
    )
    from _warehouse.tools.jev.bakeoff.protocol import (  # type: ignore[no-redef]
        BAKEOFF_VERSION,
        ModelAnswer,
        ModelError,
        ModelUnavailable,
        coerce_answer,
    )

RESULTS_SCHEMA_VERSION = "jev-bakeoff-results-1.0.0"


# --------------------------------------------------------------------------- cases


def normalise_case(raw: Mapping[str, Any], index: int = 0) -> dict[str, Any]:
    """Accept our case schema and the AgentDecisionBench shape, produce one internal shape."""
    options_raw = raw.get("options") or []
    options: list[str] = []
    for option in options_raw:
        if isinstance(option, Mapping):
            value = option.get("option_id") or option.get("id") or option.get("option")
            if value is not None:
                options.append(str(value))
        else:
            options.append(str(option))
    if len(set(options)) != len(options):
        seen, deduped = set(), []
        for option in options:
            if option not in seen:
                seen.add(option)
                deduped.append(option)
        options = deduped

    answer_key = raw.get("answer_key", raw.get("answer"))
    answer_set = raw.get("answer_set")
    if answer_set is not None and not isinstance(answer_set, (list, tuple)):
        answer_set = [answer_set]
    if answer_set is not None:
        answer_set = [str(x) for x in answer_set if x is not None]
    if answer_key is not None and not isinstance(answer_key, str):
        answer_key = str(answer_key)

    case_id = raw.get("case_id") or raw.get("id") or raw.get("qhash") or f"case-{index:04d}"
    return {
        "case_id": str(case_id),
        "source": str(raw.get("source") or "unknown"),
        "decision_point": str(raw.get("decision_point") or raw.get("dp") or "evidence.select"),
        "question": str(raw.get("question") or "Which option should be chosen?"),
        "options": options,
        "answer_key": answer_key,
        "answer_set": answer_set,
        "state": dict(raw.get("state") or {}),
        "meta": dict(raw.get("meta") or {}),
        "state_complete": bool(raw.get("state_complete", True)),
    }


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    """Read a JSONL case file. Blank lines are skipped; a malformed line names its line number."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"case file not found: {path}")
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: not JSON ({exc.msg})") from None
        if not isinstance(raw, Mapping):
            raise ValueError(f"{path}:{number}: expected an object, got {type(raw).__name__}")
        cases.append(normalise_case(raw, index=len(cases)))
    return cases


def grade(choice: str | None, case: Mapping[str, Any]) -> tuple[bool | None, bool]:
    """(correct, graded). `graded=False` means there is no key — not that the answer was wrong."""
    answer_set = case.get("answer_set")
    if answer_set:
        allowed = {str(x).strip().lower() for x in answer_set}
        if choice is None:
            return False, True
        return str(choice).strip().lower() in allowed, True
    answer_key = case.get("answer_key")
    if answer_key is not None:
        if choice is None:
            return False, True
        return str(choice).strip() == str(answer_key).strip(), True
    return None, False


# --------------------------------------------------------------------------- rows


def _agreement(choice: str | None, case: Mapping[str, Any]) -> dict[str, Any]:
    meta = case.get("meta") or {}
    jev_choice = meta.get("jev_choice")
    planner = meta.get("planner_choice")
    planner_set = {str(p) for p in planner} if isinstance(planner, (list, tuple, set)) else (
        {str(planner)} if planner is not None else None)
    return {
        "agrees_with_jev": None if jev_choice is None else str(choice) == str(jev_choice),
        "in_planner_set": None if planner_set is None else str(choice) in planner_set,
    }


def _row(case: Mapping[str, Any], model_id: str, model_kind: str, answer: ModelAnswer | None,
         *, error: str | None = None, elapsed_ms: float = 0.0) -> dict[str, Any]:
    choice = answer.choice if answer is not None else None
    correct, graded = grade(choice, case)
    agree = _agreement(choice, case)
    return {
        "schema_version": RESULTS_SCHEMA_VERSION,
        "case_id": case["case_id"],
        "source": case["source"],
        "decision_point": case["decision_point"],
        "question": case["question"],
        "options_n": len(case["options"]),
        "model_id": model_id,
        "model_kind": model_kind,
        "choice": choice,
        "confidence": None if answer is None else answer.confidence,
        "confidence_kind": None if answer is None else answer.kind,
        "delegable": bool(answer.delegable) if answer is not None else False,
        "probabilities": {} if answer is None else dict(answer.probabilities),
        "top_two_margin": None if answer is None else answer.top_two_margin,
        "answer_key": case.get("answer_key"),
        "answer_set_n": len(case.get("answer_set") or []),
        "graded": graded,
        "correct": correct,
        "agrees_with_jev": agree["agrees_with_jev"],
        "in_planner_set": agree["in_planner_set"],
        "state_complete": case.get("state_complete", True),
        "latency_ms": round(float(elapsed_ms if answer is None else answer.latency_ms), 3),
        "cost_usd": 0.0 if answer is None else round(float(answer.cost_usd), 8),
        "error": error,
        "ran_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }


def summarise_agreement(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Model-vs-harness agreement, over every case that recorded a comparison."""
    jev = [r for r in rows if r.get("agrees_with_jev") is not None]
    planner = [r for r in rows if r.get("in_planner_set") is not None]
    return {
        "cases_with_jev_choice": len(jev),
        "agrees_with_jev": (round(sum(1 for r in jev if r["agrees_with_jev"]) / len(jev), 6)
                            if jev else None),
        "cases_with_planner_choice": len(planner),
        "in_planner_set": (round(sum(1 for r in planner if r["in_planner_set"]) / len(planner), 6)
                           if planner else None),
        "note": "agreement is not accuracy: it measures likeness to the recorded harness, not truth",
    }


# --------------------------------------------------------------------------- run


class BakeoffAborted(RuntimeError):
    """A model could not run. Nothing was written."""

    def __init__(self, unavailable: ModelUnavailable, wrote: bool = False):
        self.unavailable = unavailable
        self.wrote_results = wrote
        super().__init__(f"bake-off aborted before any result was written: {unavailable}")


@dataclass
class RunOutcome:
    rows: list[dict[str, Any]]
    report: dict[str, Any]
    out_path: Path | None

    def to_dict(self) -> dict[str, Any]:
        return dict(self.report)


def run(models: Sequence[Any], cases: Sequence[Mapping[str, Any]], *,
        out_path: str | Path | None = None, limit: int | None = None,
        preflight: bool = True) -> RunOutcome:
    """Score every case with every model. Aborts (writing nothing) if a model cannot run."""
    cases = list(cases)[: limit if limit else None]
    if not cases:
        raise ValueError("no cases to run")
    models = list(models)
    if not models:
        raise ValueError("no models to run")

    # A case with no options is a refusal recorded as a benchmark item: there is no choice to
    # make. Skipping it is honest and reported by id; scoring it would manufacture an error that
    # belongs to the corpus, not the model.
    unanswerable = [c for c in cases if not c.get("options")]
    cases = [c for c in cases if c.get("options")]
    if not cases:
        raise ValueError(f"no answerable cases: all {len(unanswerable)} have zero options")

    preflights: dict[str, Any] = {}
    if preflight:
        for model in models:  # cheapest possible failure, before a single case runs
            try:
                preflights[model.model_id] = model.preflight()
            except ModelUnavailable as exc:
                raise BakeoffAborted(exc) from None

    out = Path(out_path) if out_path else None
    partial: Path | None = None
    handle = None
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        partial = out.with_name(out.name + ".partial")
        handle = partial.open("w", encoding="utf-8")

    rows: list[dict[str, Any]] = []
    started_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    started = time.perf_counter()
    try:
        for case in cases:
            assert_delegable(case["decision_point"])  # a gate is not a benchmark item
            for model in models:
                case_started = time.perf_counter()
                try:
                    raw = model.score(case["state"], case["question"], list(case["options"]))
                    answer = coerce_answer(raw, options=case["options"], model_id=model.model_id)
                    row = _row(case, model.model_id, getattr(model, "kind", "unknown"), answer)
                except ModelUnavailable:
                    raise  # fatal: no results file, ever
                except ModelError as exc:
                    row = _row(case, model.model_id, getattr(model, "kind", "unknown"), None,
                               error=str(exc), elapsed_ms=(time.perf_counter() - case_started) * 1000)
                except Exception as exc:  # noqa: BLE001 - an adapter bug is a row, not a crash
                    row = _row(case, model.model_id, getattr(model, "kind", "unknown"), None,
                               error=f"{type(exc).__name__}: {exc}",
                               elapsed_ms=(time.perf_counter() - case_started) * 1000)
                rows.append(row)
                if handle is not None:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    except ModelUnavailable as exc:
        _discard(handle, partial)
        raise BakeoffAborted(exc) from None
    except BaseException:
        _discard(handle, partial)
        raise

    if handle is not None:
        handle.close()
    elapsed_s = time.perf_counter() - started

    reports = {}
    for model in models:
        model_rows = [r for r in rows if r["model_id"] == model.model_id]
        summary = summarise(model_rows, model_id=model.model_id,
                            model_kind=getattr(model, "kind", None))
        summary["agreement"] = summarise_agreement(model_rows)
        summary["preflight"] = preflights.get(model.model_id)
        reports[model.model_id] = summary

    report = {
        "schema_version": RESULTS_SCHEMA_VERSION,
        "bakeoff_version": BAKEOFF_VERSION,
        "started_at": started_at,
        "elapsed_s": round(elapsed_s, 3),
        "cases": len(cases),
        "skipped_unanswerable": len(unanswerable),
        "skipped_case_ids": [c["case_id"] for c in unanswerable][:50],
        "keyed_cases": sum(1 for c in cases if c.get("answer_key") is not None or c.get("answer_set")),
        "ungraded_cases": sum(1 for c in cases if not (c.get("answer_key") is not None
                                                       or c.get("answer_set"))),
        "models": [m.model_id for m in models],
        "rows": len(rows),
        "coverage_points": list(COVERAGE_POINTS),
        "reports": reports,
        "comparison": comparison(list(reports.values())),
        "results_jsonl": str(out) if out else None,
        "notes": [
            "accuracy and ECE are over graded cases only; coverage is over all cases",
            "a model with coverage 0 cannot be delegated to at any tau_d, whatever its accuracy",
            "agreement measures likeness to the recorded harness, not truth",
        ],
    }
    if out is not None:
        assert partial is not None
        os.replace(partial, out)
    return RunOutcome(rows=rows, report=report, out_path=out)


def _discard(handle: Any, partial: Path | None) -> None:
    """Remove a partial file. A half-written result must never be mistaken for a result."""
    try:
        if handle is not None:
            handle.close()
    except Exception:  # noqa: BLE001
        pass
    if partial is not None and partial.exists():
        try:
            partial.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- model registry


def build_models(names: Sequence[str]) -> list[Any]:
    """Named constructors. Unknown names are refused with the list, not silently ignored."""
    from .adapters.agentdecision_local import AgentDecisionLocalModel
    from .adapters.rule_scorer import RuleScorerModel
    from .adapters.typesafe_jev import TypeSafeJevModel, systemone_model

    registry = {
        "typesafe": lambda: TypeSafeJevModel(),
        "jev": lambda: TypeSafeJevModel(),
        "systemone": lambda: systemone_model(),
        "local": lambda: AgentDecisionLocalModel(),
        "agentdecision": lambda: AgentDecisionLocalModel(),
        "rule": lambda: RuleScorerModel(),
        "baseline": lambda: RuleScorerModel(),
    }
    built = []
    for name in names:
        key = str(name).strip().lower()
        if key not in registry:
            raise ValueError(f"unknown model {name!r}; known: {', '.join(sorted(registry))}")
        built.append(registry[key]())
    return built


# --------------------------------------------------------------------------- cli


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Score decision models against benchmark cases and write JSONL + a report.")
    parser.add_argument("--cases", required=True,
                        help="JSONL case file (bakeoff schema or AgentDecisionBench join)")
    parser.add_argument("--models", default="rule",
                        help="comma-separated: typesafe, systemone, local, rule")
    parser.add_argument("--out", default=None,
                        help="results JSONL path; the report is written beside it as *.report.json")
    parser.add_argument("--limit", type=int, default=None, help="only the first N cases")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    cases = load_cases(args.cases)
    if args.limit:
        cases = cases[: args.limit]
    models = build_models([part for part in args.models.split(",") if part.strip()])
    out = Path(args.out) if args.out else None

    try:
        outcome = run(models, cases, out_path=out)
    except BakeoffAborted as exc:
        unavailable = exc.unavailable
        print(f"REFUSED: {unavailable}", file=sys.stderr)
        if unavailable.measurements:
            print("measurements: " + json.dumps(unavailable.measurements, indent=2),
                  file=sys.stderr)
        print("no results file was written.", file=sys.stderr)
        return 2

    report_path = out.with_suffix(".report.json") if out else None
    if report_path:
        report_path.write_text(json.dumps(outcome.report, indent=1, ensure_ascii=False),
                               encoding="utf-8")
    if not args.quiet:
        print(json.dumps(outcome.report["reports"], indent=1, ensure_ascii=False))
        if out:
            print(f"\nresults: {out}\nreport:  {report_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
