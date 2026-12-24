"""Score an evidence selector against the counterfactual labels, and score the incumbent too.

WHAT IS BEING SCORED
--------------------
The labels from ``labels.py`` are the answer key. Two selectors are scored against them on the same
metric, on the same unit:

* the RULE SCORER in ``_warehouse/tools/jev/evidence.py`` - ``extract`` -> ``gate`` -> ``rank``,
  exactly the functions production calls, so the number is about the scorer and not about a
  re-implementation of it;
* the PLANNER's actual choice - the set FULL ran with. It is the incumbent and it always "selects
  everything it selected", so its precision@|P| is the number the new scorer has to beat.

Metrics: precision@k and recall of NECESSARY files at k = 1, 3, 5; whether the top-k set ALONE
would have produced a valid artefact (looked up in the matrix - a real run, never inferred);
and the rank correlation between JEV score and file importance.

A selector that ranks nothing (the planner) is not given a fake k=1,3,5 curve: it is scored at
k = |P|, the one operating point it actually chose, and that is stated in the output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

GENESIS_ROOT = Path(__file__).resolve().parents[4]
for _p in (GENESIS_ROOT, GENESIS_ROOT / "_warehouse" / "tools" / "gaot1_durability"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from _warehouse.tools.jev.counterfactual import labels as labels_mod  # noqa: E402
from _warehouse.tools.jev.counterfactual import variants as variants_mod  # noqa: E402

KS = (1, 3, 5)

#: Numeric importance for the rank correlation. The axis is "does this file matter", so BOTH
#: necessity facts score 2.0 - the old single NECESSARY was exactly their union, and keeping the
#: number identical is what makes a Spearman from an older report comparable with a new one. The
#: SPLIT still matters for precision@k and for any decision to cut a packet; it just cannot be
#: expressed on one numeric axis without inventing a weight. SUFFICIENT-only files sit halfway and
#: IRRELEVANT at zero. HARMFUL is outside FULL and cannot appear on the ranking axis.
IMPORTANCE = {"NECESSARY_FOR_VALIDITY": 2.0, "NECESSARY_FOR_COMPLETION": 2.0,
              "SUFFICIENT": 1.0, "IRRELEVANT": 0.0, "HARMFUL": 0.0}


def jev_rank(unit: Mapping[str, Any], candidates: Sequence[str] | None = None,
             root: Path | None = None, boundary_rel: str | None = None) -> list[dict[str, Any]]:
    """Run the production scorer over the unit's boundary and return every candidate's score.

    ``candidates`` names boundary-relative files; the return value is in boundary-relative terms so
    it lines up with the labels, which are boundary-relative too.
    """
    root = Path(root or GENESIS_ROOT)
    from _warehouse.tools.jev import evidence  # noqa: PLC0415

    boundary_rel = boundary_rel or variants_mod.posix(unit["boundary"])
    boundary = root / boundary_rel
    scored_unit = dict(unit)
    scored_unit["boundary"] = boundary_rel
    own = [root / variants_mod.posix(unit["boundary"]) / variants_mod.output_rel_inside_boundary(unit)]
    extracted = evidence.extract(scored_unit, root, boundary, own_outputs=own)
    survivors = []
    for cand in extracted:
        if evidence.gate(cand, scored_unit, evidence.DEFAULT_FILE_CAP_CHARS) is None:
            survivors.append(cand)
    ranked = evidence.rank(survivors)
    prefix = boundary_rel.rstrip("/") + "/"
    rows = []
    wanted = {variants_mod.posix(c) for c in candidates} if candidates else None
    for cand in ranked:
        rel = variants_mod.posix(cand.path)
        rel = rel[len(prefix):] if rel.startswith(prefix) else rel
        if wanted is not None and rel not in wanted:
            continue
        rows.append({"path": rel, "score": round(float(cand.score or 0.0), 6),
                     "rank": cand.rank, "features": {k: v for k, v in cand.features.items()
                                                     if k in ("size_bytes", "is_declared_input",
                                                              "stage_relevance",
                                                              "is_prior_stage_output",
                                                              "lexical_overlap", "cited_by")}})
    return rows


def _spearman(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Spearman rho with tie-averaged ranks. None when fewer than 3 points or no variance."""
    n = len(xs)
    if n < 3 or len(ys) != n:
        return None

    def rank(values):
        order = sorted(range(n), key=lambda i: values[i])
        ranks = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and values[order[j + 1]] == values[order[i]]:
                j += 1
            average = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                ranks[order[k]] = average
            i = j + 1
        return ranks

    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 4)


def _variant_for_set(rows: Sequence[Mapping[str, Any]], files: Sequence[str]) -> Mapping[str, Any] | None:
    key = frozenset(variants_mod.posix(f) for f in files)
    for row in rows:
        if frozenset(variants_mod.posix(f) for f in (row.get("files_included") or [])) == key:
            return row
    return None


def score_selection(ranked: Sequence[str], necessary: set[str], rows: Sequence[Mapping[str, Any]],
                    ks: Sequence[int] = KS) -> dict[str, Any]:
    """precision@k / recall@k / top-k-alone-succeeds for one ranked list."""
    out: dict[str, Any] = {"ranked": list(ranked), "necessary_count": len(necessary), "at_k": {}}
    for k in ks:
        top = list(ranked)[:k]
        hits = [name for name in top if name in necessary]
        top_row = _variant_for_set(rows, top)
        valid_subset = None
        if top_row is None:
            # k alone was never run: say whether ANY run confined to this top-k set was valid.
            subset_runs = [row for row in rows
                           if set(variants_mod.posix(f) for f in (row.get("files_included") or []))
                           <= set(top)]
            verdicts = [labels_mod.row_status(row) for row in subset_runs]
            valid_subset = any(v is True for v in verdicts)
        out["at_k"][str(k)] = {
            "top_k": top,
            "hits": hits,
            # None, not 0.0: with no NECESSARY file on the unit there is nothing to be precise
            # about, and a zero would read as a miss.
            "precision_at_k": (round(len(hits) / k, 4) if k else None) if necessary else None,
            "recall": (round(len(hits) / len(necessary), 4) if necessary else None),
            "precision_defined": bool(necessary),
            "topk_run": (top_row or {}).get("variant_id"),
            "topk_alone_valid": labels_mod.row_status(top_row),
            "any_run_within_topk_valid": valid_subset,
            "topk_status": ("run" if top_row else "not_run"),
        }
    return out


def score_experiment(experiment_id: str, *, planner_set: Sequence[str] | None = None,
                     root: Path | None = None) -> dict[str, Any]:
    root = Path(root or GENESIS_ROOT)
    record = variants_mod.load_experiment(experiment_id, root)
    rows = labels_mod.load_matrix(experiment_id, root)
    report = labels_mod.label_experiment(experiment_id, root=root)

    unit = variants_mod.load_unit(root / record["source_manifest"], record["unit"])
    necessary = {item["file"] for item in report["files"] if item["flags"]["necessary"]}
    ranked_rows = jev_rank(unit, candidates=record["candidates"], root=root)
    ordered = [row["path"] for row in ranked_rows]

    rule = score_selection(ordered, necessary, rows)
    rule["scores"] = {row["path"]: row["score"] for row in ranked_rows}
    rule["ranked_detail"] = ranked_rows

    full_row = next((row for row in rows if row.get("kind") == "full"), None)
    incumbent_files = [variants_mod.posix(f) for f in (planner_set if planner_set is not None
                                                      else (full_row or {}).get("files_included") or [])]
    incumbent = score_selection(incumbent_files, necessary, rows, ks=(len(incumbent_files),)
                                if incumbent_files else (0,))
    incumbent["selector"] = "planner (incumbent)"
    incumbent["files"] = incumbent_files
    incumbent["precision_at_selected"] = (
        round(len([f for f in incumbent_files if f in necessary]) / len(incumbent_files), 4)
        if incumbent_files and necessary else None)
    incumbent["recall_at_selected"] = (
        round(len([f for f in incumbent_files if f in necessary]) / len(necessary), 4)
        if incumbent_files and necessary else None)
    incumbent["set_alone_valid"] = labels_mod.row_status(full_row) if full_row else None
    # The smallest VALID set, over aggregate validity rather than any one run: with repeats a
    # single lucky run is not evidence that a smaller packet works.
    by_set: dict[frozenset[str], list[dict]] = {}
    for row in rows:
        by_set.setdefault(frozenset(variants_mod.posix(f) for f in (row.get("files_included") or [])),
                          []).append(row)
    minimal = None
    for key, group in sorted(by_set.items(), key=lambda item: len(item[0])):
        if not key or len(key) >= len(incumbent_files):
            continue
        agg = labels_mod.aggregate(group)
        if agg["family"] == "valid" and agg["stability"] in {"STABLE", "INCOMPLETE"}:
            minimal = {"files_included": sorted(key), "spread": agg["spread"]}
            break
    incumbent["wasted_files_vs_minimal_valid"] = (
        len(incumbent_files) - len(minimal["files_included"]) if minimal else None)
    incumbent["minimal_valid_set"] = (minimal or {}).get("files_included")

    importance_pairs = [(row["score"], IMPORTANCE.get(
        next(item["primary"] for item in report["files"] if item["file"] == row["path"]), 0.0))
        for row in ranked_rows
        if next((item["primary"] for item in report["files"] if item["file"] == row["path"]),
                "UNKNOWN") in IMPORTANCE]
    rho = _spearman([p[0] for p in importance_pairs], [p[1] for p in importance_pairs])

    verdict = {
        "rule_precision_at_3": rule["at_k"]["3"]["precision_at_k"],
        "rule_recall_at_3": rule["at_k"]["3"]["recall"],
        "planner_precision": incumbent["precision_at_selected"],
        "planner_recall": incumbent["recall_at_selected"],
        "necessary_count": len(necessary),
    }
    beaten = (verdict["rule_precision_at_3"] is not None
              and verdict["planner_precision"] is not None
              and verdict["rule_precision_at_3"] > verdict["planner_precision"])
    result = {
        "experiment_id": experiment_id, "unit": record["unit"],
        "necessary": sorted(necessary), "labels": report["counts"],
        "rule_scorer": rule, "planner_incumbent": incumbent,
        "spearman_jev_vs_importance": rho, "spearman_points": len(importance_pairs),
        "verdict": {**verdict, "plan_rule_beats_planner_on_precision_at_3": beaten},
    }
    out = root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "score.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def render(result: Mapping[str, Any]) -> str:
    lines = [f"unit {result['unit']}  experiment {result['experiment_id']}",
             f"NECESSARY files: {len(result['necessary'])}  labels: {json.dumps(result['labels'])}",
             ""]
    lines.append("RULE SCORER (evidence.py: extract -> gate -> rank)")
    lines.append(f"  {'k':<3}{'precision@k':<14}{'recall@k':<12}{'top-k run':<24}{'alone valid'}")
    for k, block in result["rule_scorer"]["at_k"].items():
        lines.append(f"  {k:<3}{str(block['precision_at_k']):<14}{str(block['recall']):<12}"
                     f"{str(block['topk_run']):<24}{str(block['topk_alone_valid'])}")
    lines.append("")
    inc = result["planner_incumbent"]
    lines.append(f"PLANNER (incumbent)  k={len(inc['files'])}  "
                 f"precision={inc['precision_at_selected']}  recall={inc['recall_at_selected']}  "
                 f"set_alone_valid={inc['set_alone_valid']}  "
                 f"wasted_vs_minimal_valid={inc['wasted_files_vs_minimal_valid']}")
    lines.append(f"SPEARMAN rho (JEV score vs importance) = {result['spearman_jev_vs_importance']} "
                 f"over {result['spearman_points']} point(s)")
    lines.append(f"VERDICT {json.dumps(result['verdict'])}")
    lines.append("")
    lines.append("RANKED")
    for row in result["rule_scorer"]["ranked_detail"]:
        lines.append(f"  {row['score']:>8}  {row['path']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="score evidence selectors against counterfactual labels")
    ap.add_argument("--experiment", required=True)
    ap.add_argument("--planner-set", nargs="*", default=None)
    args = ap.parse_args(argv)
    print(render(score_experiment(args.experiment, planner_set=args.planner_set)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
