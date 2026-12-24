"""The existing evidence rule scorer, exposed as a zero-cost baseline for the bake-off.

WHY IT IS A BASELINE AND NOT A CONTENDER
----------------------------------------
This wraps `evidence.py` unchanged: the same weighted feature sum, the same `rank()` ordering
(descending score, path ascending as the deterministic tiebreak), the same decision point
(`evidence.select`). It produces a choice and NO probability, because that is what it actually
has — `delegation.rule_scorer_confidence()` is used rather than a hand-made object, so the
bake-off and the delegation code cannot drift into different stories about what this scorer knows.

Consequence in the report: coverage 0.0, ECE undefined. A rule scorer cannot be delegated to at any
`tau_d`, whatever its accuracy. That is the finding this baseline exists to make unavoidable, and
`metrics.summarise()` says it in `coverage_note` rather than printing a misleading 0.0 ECE.

TWO INPUT SHAPES
----------------
`score()` reads the scores the scorer already produced, so no repo pool is needed to replay a
recorded decision:

    state["scores"]      {"<option_id>": score, ...}                 (shadow records carry this)
    state["candidates"]  [{"option_id": ..., "score": ...}, ...]      (alternate shape)

For a live run, pass `scorer=callable(state, question, options) -> {option_id: score}` and the
ordering is applied to whatever it returns. The ordering rule lives in `_order` and is pinned
against `evidence.rank()` in the tests, so a change to the scorer's tiebreak breaks a test here.
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

try:  # package import
    from ...evidence import DECISION_POINT_ID, rank as evidence_rank  # noqa: F401
    from ..protocol import ModelError, ModelUnavailable, non_probabilistic_answer
except ImportError:  # direct execution
    from pathlib import Path as _Path

    for _parent in _Path(__file__).resolve().parents:
        if (_parent / "_warehouse" / "tools" / "jev" / "evidence.py").exists():
            sys.path.insert(0, str(_parent))
            break
    from _warehouse.tools.jev.evidence import DECISION_POINT_ID, rank as evidence_rank  # type: ignore  # noqa: F401,E501
    from _warehouse.tools.jev.bakeoff.protocol import (  # type: ignore[no-redef]
        ModelError,
        ModelUnavailable,
        non_probabilistic_answer,
    )

CLASSIFIER_ID = "jev-evidence-rules-1.0.0"


def _score_table(state: Mapping[str, Any]) -> dict[str, float]:
    """Read the scorer's own output out of the state, in either supported shape."""
    table: dict[str, float] = {}
    raw_scores = state.get("scores")
    if isinstance(raw_scores, Mapping):
        for key, value in raw_scores.items():
            try:
                table[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
    candidates = state.get("candidates")
    if isinstance(candidates, Sequence) and not isinstance(candidates, (str, bytes)):
        for item in candidates:
            if isinstance(item, Mapping) and item.get("option_id") is not None:
                try:
                    table[str(item["option_id"])] = float(item.get("score") or 0.0)
                except (TypeError, ValueError):
                    continue
    return table


def _order(scores: Mapping[str, float], options: Sequence[str]) -> list[tuple[str, float]]:
    """Descending score, option id ascending as tiebreak — `evidence.rank()`'s key exactly.

    `rank()` sorts `(-score, path)`; a missing score is treated as 0.0, as the scorer's own
    `c.score or 0.0` does.
    """
    return sorted(((option, float(scores.get(option, 0.0))) for option in options),
                  key=lambda pair: (-pair[1], pair[0]))


@dataclass
class RuleScorerModel:
    """Zero-cost baseline. Never claims a probability; never costs anything; never needs a key."""

    model_id: str = CLASSIFIER_ID
    kind: str = "rule"
    decision_point: str = DECISION_POINT_ID
    scorer: Callable[[dict, str, list[str]], Mapping[str, float]] | None = None

    def preflight(self) -> dict[str, Any]:
        """Always ready: no credential, no weights, no network."""
        return {"model_id": self.model_id, "ready": True, "cost_usd": 0.0,
                "probability": "none by construction (rule_based_scorer_no_calibrated_probability)"}

    def score(self, state: dict, question: str, options: list[str]) -> dict:
        options = [str(o) for o in options]
        if not options:
            raise ModelError(self.model_id, "case has no options")
        started = time.perf_counter()
        if self.scorer is not None:
            produced = self.scorer(state, question, options)
            if not isinstance(produced, Mapping):
                raise ModelError(self.model_id, "injected scorer did not return a mapping")
            scores = {str(k): float(v) for k, v in produced.items()}
        else:
            scores = _score_table(state if isinstance(state, Mapping) else {})
        available = [option for option in options if option in scores]
        if not available:
            raise ModelError(
                self.model_id,
                "no scores in the case state: this baseline reads the scorer's recorded output "
                "(state['scores'] or state['candidates']) and does not re-extract features",
            )
        ordered = _order(scores, available)
        choice = ordered[0][0]
        latency = (time.perf_counter() - started) * 1000.0

        answer = non_probabilistic_answer(
            choice=choice, model_id=self.model_id, probabilities={},
            latency_ms=latency, cost_usd=0.0,
            basis=(f"{CLASSIFIER_ID}: weighted feature sum over the boundary pool; "
                   f"top-two margin is diagnostic only, not c(s)"),
            raw={"order": [{"option_id": o, "score": s} for o, s in ordered[:10]],
                 "score_table": {o: s for o, s in ordered}},
        )
        margin = (ordered[0][1] - ordered[1][1]) if len(ordered) > 1 else None
        return {**answer.to_dict(),
                "top_two_margin": None if margin is None else round(margin, 6),
                "top_two_margin_kind": "diagnostic_only_not_a_probability",
                "raw": answer.raw}
