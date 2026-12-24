"""Scoring: accuracy, coverage, accuracy-at-coverage, ECE, overconfidence — and their refusals.

Every metric here can return `None`, and `None` means "this number does not exist for this
model", not zero. A rule scorer has no probability, so its ECE is not 0 — it is undefined, and
printing 0.0 would make an uncalibrated scorer look perfectly calibrated. Same for accuracy over
cases with no answer key: undefined, not 0%.

DEFINITIONS (fixed here so a number can be argued with)
------------------------------------------------------
graded case   an answer key exists. `accuracy` and `ECE` are computed over graded cases only.
coverage      share of ALL cases where the model produced a usable probability (`confidence is
              not None`) — i.e. the share that could be delegated at any threshold. Independent
              of whether a key exists, because it is a property of the model, not of the truth.
acc@cov(x)    accuracy on the most-confident x% of the model's DELEGABLE graded cases. Ties
              broken by case_id so the number is reproducible. This is the number that answers
              "if we let this model decide the x% it is surest about, how often is it right?"
ECE           equal-width bins over [0,1], weighted by bin population, using |mean confidence -
              accuracy| per bin. 10 bins by default. Insensitive to bin count only to ~0.01, which
              is stated rather than hidden.
overconf      mean(confidence - correct). Positive = the model claims more than it delivers.
              This is the quantity that precedes a confident wrong choice at an irreversible step.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, Sequence

DEFAULT_BINS = 10
COVERAGE_POINTS: tuple[int, ...] = (50, 70, 90, 95)


def _valid(pairs: Iterable[tuple[float, bool]]) -> list[tuple[float, bool]]:
    return [(float(c), bool(k)) for c, k in pairs if c is not None and math.isfinite(float(c))]


def accuracy(pairs: Sequence[tuple[float | None, bool | None]]) -> float | None:
    """Share correct. `None` when nothing was graded — never a silent 0.0."""
    graded = [(c, k) for c, k in pairs if k is not None]
    if not graded:
        return None
    return sum(1 for _, k in graded if k) / len(graded)


def coverage(rows: Iterable[Mapping[str, Any]]) -> float:
    """Share of all cases that carry a real probability. 0.0 is a real answer here."""
    rows = list(rows)
    if not rows:
        return 0.0
    return sum(1 for r in rows if r.get("confidence") is not None) / len(rows)


def expected_calibration_error(pairs: Sequence[tuple[float, bool]], n_bins: int = DEFAULT_BINS,
                               ) -> float | None:
    """Population-weighted |confidence - accuracy| over equal-width bins."""
    data = _valid(pairs)
    if not data:
        return None
    bins: list[list[tuple[float, bool]]] = [[] for _ in range(n_bins)]
    for conf, correct in data:
        index = min(int(conf * n_bins), n_bins - 1)
        bins[index].append((conf, correct))
    total = len(data)
    ece = 0.0
    for bucket in bins:
        if not bucket:
            continue
        mean_conf = sum(c for c, _ in bucket) / len(bucket)
        mean_acc = sum(1 for _, k in bucket if k) / len(bucket)
        ece += (len(bucket) / total) * abs(mean_conf - mean_acc)
    return round(ece, 6)


def mean_overconfidence(pairs: Sequence[tuple[float, bool]]) -> float | None:
    """mean(confidence - correct). Positive is the overconfidence gap."""
    data = _valid(pairs)
    if not data:
        return None
    return round(sum(c for c, _ in data) / len(data) - sum(1 for _, k in data if k) / len(data), 6)


def brier(pairs: Sequence[tuple[float, bool]]) -> float | None:
    """Mean squared error of the probability. Kept because ECE can hide a badly-shaped model."""
    data = _valid(pairs)
    if not data:
        return None
    return round(sum((c - (1.0 if k else 0.0)) ** 2 for c, k in data) / len(data), 6)


def accuracy_at_coverage(graded: Sequence[tuple[str, float, bool]], pct: int) -> dict[str, Any] | None:
    """Accuracy on the most-confident `pct`% of delegable graded cases.

    `graded` is [(case_id, confidence, correct)]. Returns the accuracy plus n and k so the number
    can be recomputed by hand; `None` when the model delegated nothing that could be graded.
    """
    if not (0 < pct <= 100):
        raise ValueError(f"coverage point must be in (0, 100], got {pct}")
    delegable = sorted([(cid, float(c), bool(k)) for cid, c, k in graded if c is not None],
                       key=lambda row: (-row[1], row[0]))
    if not delegable:
        return None
    n = len(delegable)
    k = max(1, math.ceil(n * pct / 100))
    kept = delegable[:k]
    return {
        "at_coverage_pct": pct,
        "n_delegable_graded": n,
        "n_kept": k,
        "accuracy": round(sum(1 for _, _, correct in kept if correct) / k, 6),
        "threshold_confidence": round(kept[-1][1], 6),
    }


def summarise(rows: Sequence[Mapping[str, Any]], *, model_id: str | None = None,
              model_kind: str | None = None) -> dict[str, Any]:
    """Per-model report. Every field either has a value or explains why it does not."""
    rows = list(rows)
    if not rows:
        return {"model_id": model_id, "cases": 0, "note": "no rows"}
    graded_pairs = [(r.get("confidence"), r.get("correct")) for r in rows if r.get("graded")]
    conf_pairs = [(r.get("confidence"), bool(r.get("correct")))
                  for r in rows if r.get("graded") and r.get("confidence") is not None]
    graded_delegable = [(str(r["case_id"]), float(r["confidence"]), bool(r["correct"]))
                        for r in rows if r.get("graded") and r.get("confidence") is not None]
    errors = [r for r in rows if r.get("error")]
    delegable = [r for r in rows if r.get("confidence") is not None]

    report: dict[str, Any] = {
        "model_id": model_id or rows[0].get("model_id"),
        "model_kind": model_kind or rows[0].get("model_kind"),
        "cases": len(rows),
        "graded_cases": sum(1 for r in rows if r.get("graded")),
        "ungraded_cases": sum(1 for r in rows if not r.get("graded")),
        "delegable_cases": len(delegable),
        "coverage": round(coverage(rows), 6),
        "accuracy": accuracy(graded_pairs),
        "accuracy_n": sum(1 for r in rows if r.get("graded")),
        "ece": expected_calibration_error(conf_pairs),
        "ece_bins": DEFAULT_BINS,
        "mean_overconfidence": mean_overconfidence(conf_pairs),
        "brier": brier(conf_pairs),
        "errors": len(errors),
        "mean_latency_ms": round(sum(float(r.get("latency_ms") or 0.0) for r in rows) / len(rows), 3),
        "total_cost_usd": round(sum(float(r.get("cost_usd") or 0.0) for r in rows), 8),
        "cost_per_case_usd": round(sum(float(r.get("cost_usd") or 0.0) for r in rows) / len(rows), 8),
    }
    report["accuracy_at_coverage"] = {
        f"acc@{pct}": accuracy_at_coverage(graded_delegable, pct) for pct in COVERAGE_POINTS
    }
    if report["coverage"] == 0.0:
        report["coverage_note"] = (
            "no case carried a probability: this model is non-delegable, so coverage is 0 by "
            "construction and accuracy-at-coverage is undefined, not bad")
    if report["accuracy"] is None:
        report["accuracy_note"] = "no graded cases: every answer key was null"
    if report["ece"] is None:
        report["ece_note"] = "undefined without probabilities on graded cases"
    return report


def comparison(reports: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Everything a decision needs in one object: who may be delegated to, and at what price."""
    by_model = {str(r.get("model_id")): r for r in reports}
    delegable = {m: r for m, r in by_model.items() if (r.get("coverage") or 0) > 0}
    keyed = {m: r for m, r in by_model.items() if r.get("accuracy") is not None}
    best = None
    if keyed:
        best = max(keyed.items(),
                   key=lambda kv: (kv[1].get("accuracy") or 0.0,
                                   -(kv[1].get("mean_overconfidence") or 0.0)))[0]
    cheapest = min(by_model.items(), key=lambda kv: kv[1].get("cost_per_case_usd") or 0.0)[0] \
        if by_model else None
    return {
        "models": len(by_model),
        "with_probabilities": sorted(delegable),
        "without_probabilities": sorted(set(by_model) - set(delegable)),
        "scored_against_keys": sorted(keyed),
        "best_accuracy": best,
        "cheapest": cheapest,
        "note": ("a model without probabilities cannot be delegated to at any tau_d, whatever its "
                 "accuracy; read `with_probabilities` before `best_accuracy`"),
    }
