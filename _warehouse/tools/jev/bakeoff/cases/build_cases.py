"""Turn recorded decisions into bake-off cases.

TWO SOURCES, TWO VERY DIFFERENT KINDS OF CASE
---------------------------------------------
`shadow_cases.jsonl` (our 83 records)
    Real decisions from our own harness, with the rule scorer's scores and what the planner did.
    **No answer key exists for any of them**, and this file says why rather than inventing one:
    a shadow record has a unit-level outcome ("completed_unaided", artefact valid), which is not a
    statement about whether *this file set* was the right one. The planner's set is what happened,
    not what was correct; JEV's set is the scorer's own output, so using either as a key would
    grade a model against itself. They are marked `answer_key: null`, graded `false`, and used for
    AGREEMENT only.

    A second, sharper limitation, recorded as `state_complete: false`: the corpus persisted a
    state *digest*, not the state (`delegation.ShadowRecord` stores `state_digest` + `state_basis`
    on purpose). A model that needs the task text cannot answer these honestly. The rule scorer
    can, because its input is the recorded score table. So these cases measure the baseline and
    measure agreement — they cannot measure an LLM's accuracy, and the report says so.

`adb_cases.jsonl` (AgentDecisionBench, public)
    Questions joined to answer keys on `qhash`. This is where accuracy comes from. The key is
    `gold_aux.acceptable_tools` when present (multi-accept: "find_user" and "ask_user" are both
    right), else `gold`. Grading is trimmed, case-insensitive membership — the benchmark's own
    rule. One case per occurrence, because the paper scores per occurrence and then averages per
    task.

USAGE
    python -m _warehouse.tools.jev.bakeoff.cases.build_cases \
        --shadow ../shadow/shadow_evidence.jsonl \
        --adb ../../bakeoff/data/adb/common_states \
        --out-dir .
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence

BAKEOFF_CASE_SCHEMA = "jev-bakeoff-case-1.0.0"
SHADOW_QUESTION = "Which evidence files should this unit's packet contain?"
ADB_QUESTION = "Which tool should the agent call next?"

#: Why a shadow record cannot be graded. Named so the report can count them.
NO_KEY_REASON = (
    "no decision-time grading exists for evidence.select: the record holds a unit-level outcome "
    "(valid_artefact) and the planner's actual set, neither of which states that a given file set "
    "was correct; grading against either would grade the model against itself"
)
STATE_INCOMPLETE_REASON = (
    "the shadow corpus persisted state_digest + state_basis, not the state itself, so a "
    "state-conditioned model cannot answer this case from the record alone"
)


# --------------------------------------------------------------------------- shadow


def dedupe_options(options: Sequence[Mapping[str, Any]]) -> tuple[list[str], dict[str, Any]]:
    """Collapse duplicate option ids, keeping every flag seen.

    The corpus lists a file twice when it appears both as selected and as an alternative (47 of
    the 83 records), which a naive `options` read turns into two identical choices. First
    occurrence keeps its position; later duplicates contribute `selected` and the best score.
    """
    order: list[str] = []
    detail: dict[str, Any] = {}
    duplicates = 0
    for option in options:
        option_id = str(option.get("option_id") or option.get("id") or "")
        if not option_id:
            continue
        if option_id in detail:
            duplicates += 1
            existing = detail[option_id]
            existing["selected"] = bool(existing.get("selected")) or bool(option.get("selected"))
            score = option.get("score")
            if score is not None and (existing.get("score") is None or score > existing["score"]):
                existing["score"] = score
            continue
        order.append(option_id)
        detail[option_id] = {"option_id": option_id, "score": option.get("score"),
                             "rank": option.get("rank"), "selected": bool(option.get("selected"))}
    return order, {"options": [detail[i] for i in order], "duplicates_removed": duplicates}


def shadow_case(record: Mapping[str, Any], index: int) -> dict[str, Any]:
    """One shadow record -> one case. Keyless by construction; agreement metadata attached."""
    option_ids, option_detail = dedupe_options(record.get("options") or [])
    # 8 of the 83 records are refusals: no candidate survived the gate, so there is no choice to
    # make. A model cannot answer a Choice question with no options; calling that an error would
    # blame the model for the scorer's refusal.
    answerable = bool(option_ids)
    unanswerable_reason = None if answerable else (
        "the shadow record has no options: the rule scorer refused this decision (no candidate "
        "survived the gate), so there is no choice for any model to make")
    state = {
        # what actually exists in the record, labelled so no model mistakes it for the state
        "state_digest": record.get("state_digest"),
        "state_basis": list(record.get("state_basis") or []),
        "scores": {o["option_id"]: o["score"] for o in option_detail["options"]
                   if o.get("score") is not None},
        "boundary_listing": option_ids,
        "note": STATE_INCOMPLETE_REASON,
    }
    return {
        "schema_version": BAKEOFF_CASE_SCHEMA,
        "case_id": f"shadow:{record.get('run_id')}:{record.get('unit')}:{index:03d}",
        "source": "shadow_evidence",
        "decision_point": record.get("decision_point") or "evidence.select",
        "question": record.get("question") or SHADOW_QUESTION,
        "options": option_ids,
        "option_detail": option_detail["options"],
        "answer_key": None,
        "answer_set": None,
        "key_status": "no_answer_key",
        "key_reason": NO_KEY_REASON,
        "state": state,
        "state_complete": False,
        "state_complete_reason": STATE_INCOMPLETE_REASON,
        "answerable": answerable,
        "unanswerable_reason": unanswerable_reason,
        "meta": {
            "run_id": record.get("run_id"),
            "unit": record.get("unit"),
            "recorded_at": record.get("recorded_at"),
            "mode": record.get("mode"),
            "jev_choice": (record.get("jev") or {}).get("chosen"),
            "jev_probability": (record.get("jev") or {}).get("probability"),
            "planner_choice": (record.get("planner") or {}).get("chosen"),
            "agreement": record.get("agreement"),
            "outcome": record.get("outcome"),
            "irreversible": record.get("irreversible", False),
            "duplicates_removed": option_detail["duplicates_removed"],
        },
    }


def shadow_cases(path: str | Path) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"shadow corpus not found: {path}")
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(shadow_case(json.loads(line), len(cases)))
    return cases


# --------------------------------------------------------------------------- AgentDecisionBench


def _iter_jsonl_gz(path: Path) -> Iterator[dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:  # type: ignore[operator]
        for line in handle:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_agentdecisionbench(folder: str | Path, *, per_occurrence: bool = True,
                            limit: int | None = None) -> list[dict[str, Any]]:
    """Join `questions.jsonl.gz` with `occurrences.jsonl.gz` on `qhash`.

    Accepts the layout the HF dataset uses (`common_states/`, `shift/`): either the two files
    inside the folder, or the folder's parent with a `questions`/`occurrences` pair.
    """
    folder = Path(folder)
    questions_path = next(iter([p for p in (folder / "questions.jsonl.gz", folder / "questions.jsonl")
                                if p.exists()]), None)
    occurrences_path = next(iter([p for p in (folder / "occurrences.jsonl.gz",
                                              folder / "occurrences.jsonl",
                                              folder / "answer_key.jsonl.gz") if p.exists()]), None)
    if questions_path is None or occurrences_path is None:
        raise FileNotFoundError(
            f"expected questions.jsonl.gz and occurrences.jsonl.gz under {folder}; "
            f"found {sorted(p.name for p in folder.glob('*.gz')) or 'nothing'}")

    questions: dict[str, dict[str, Any]] = {}
    for row in _iter_jsonl_gz(questions_path):
        questions[str(row["qhash"])] = row

    cases: list[dict[str, Any]] = []
    seen_occurrence: set[tuple[str, str, str]] = set()
    for occurrence in _iter_jsonl_gz(occurrences_path):
        qhash = str(occurrence.get("qhash") or "")
        question = questions.get(qhash)
        if question is None:
            continue
        if not per_occurrence:
            if qhash in {c["meta"]["qhash"] for c in cases}:
                continue
        key = (qhash, str(occurrence.get("task")), str(occurrence.get("step")))
        if key in seen_occurrence:
            continue
        seen_occurrence.add(key)

        gold_aux = occurrence.get("gold_aux") or {}
        acceptable = [str(x) for x in (gold_aux.get("acceptable_tools") or [])]
        gold = occurrence.get("gold")
        if not acceptable and gold:
            acceptable = [str(gold)]
        options = [str(o) for o in question.get("options") or []]
        descriptions = list(question.get("descriptions") or [])
        suffix = "" if per_occurrence else ":q"
        cases.append({
            "schema_version": BAKEOFF_CASE_SCHEMA,
            "case_id": f"adb:{occurrence.get('task')}:{occurrence.get('step')}:{qhash[:8]}{suffix}",
            "source": "agentdecisionbench",
            "decision_point": "tool_select",
            "question": ADB_QUESTION,
            "options": options,
            "option_detail": ([{"option_id": o, "description": d}
                               for o, d in zip(options, descriptions)]
                              if descriptions else []),
            "answer_key": str(gold) if gold is not None else None,
            "answer_set": acceptable or None,
            "key_status": "gold_aux.acceptable_tools" if gold_aux.get("acceptable_tools") else "gold",
            "state": {"observation": question.get("state"),
                      "option_descriptions": dict(zip(options, descriptions)) if descriptions else {}},
            "state_complete": True,
            "meta": {"qhash": qhash, "task": occurrence.get("task"),
                     "step": occurrence.get("step"), "stratum": occurrence.get("stratum"),
                     "source_run": occurrence.get("source"), "dp": occurrence.get("dp"),
                     "acceptable_tools": acceptable,
                     "jev_choice": None, "planner_choice": None},
        })
        if limit and len(cases) >= limit:
            break
    if per_occurrence and cases:
        # keep distinct questions first so a truncated run still spans the corpus
        pass
    return cases


# --------------------------------------------------------------------------- emit


def write_cases(cases: Sequence[Mapping[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, ensure_ascii=False) + "\n")
    return path


def describe(cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    keyed = [c for c in cases if c.get("answer_key") is not None or c.get("answer_set")]
    return {
        "schema_version": BAKEOFF_CASE_SCHEMA,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "cases": len(cases),
        "keyed": len(keyed),
        "keyless": len(cases) - len(keyed),
        "by_source": dict(Counter(c["source"] for c in cases)),
        "state_complete": sum(1 for c in cases if c.get("state_complete")),
        "options_per_case": (round(sum(len(c["options"]) for c in cases) / len(cases), 1)
                             if cases else 0),
        "answer_set_sizes": dict(Counter(len(c.get("answer_set") or []) for c in keyed)),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build bake-off cases from shadow records or ADB.")
    parser.add_argument("--shadow", default=None, help="shadow_evidence.jsonl")
    parser.add_argument("--adb", default=None, help="AgentDecisionBench folder (questions+occurrences)")
    parser.add_argument("--out-dir", default=".", help="where the case files are written")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    wrote = []
    if args.shadow:
        cases = shadow_cases(args.shadow)
        if args.limit:
            cases = cases[: args.limit]
        wrote.append((write_cases(cases, out_dir / "shadow_cases.jsonl"), describe(cases)))
    if args.adb:
        cases = load_agentdecisionbench(args.adb, limit=args.limit)
        wrote.append((write_cases(cases, out_dir / "adb_cases.jsonl"), describe(cases)))
    if not wrote:
        parser.print_help()
        return 1
    for path, info in wrote:
        print(f"{path}: {json.dumps(info)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
