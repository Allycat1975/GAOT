"""The one interface every decision model in the bake-off implements.

WHY A PROTOCOL AND NOT ANOTHER RECORD TYPE
------------------------------------------
`delegation.py` already fixed the vocabulary for this problem:

    c(s) = p(o | s)          the probability of the CHOSEN option
    delegate iff c(s) >= tau_d,  tau_d = max(0, q_L - dC/V)

A bake-off exists to decide which model may be trusted with that number. So every adapter here
must return a probability *or say that it cannot*. There is no third option and no "score" field
that a reader could mistake for one — `ChosenConfidence` is the only confidence object we produce,
and a non-probabilistic answer comes out of it with `probability=None`, exactly as
`evidence.confidence_of()` produces for the rule scorer.

WHAT AN ADAPTER MUST RETURN
---------------------------
`score(state, question, options)` returns a mapping with six required keys:

    probabilities  {option_id: float in [0,1]}   may be {} when the model cannot supply one
    choice         one of `options`
    confidence     p(choice) — float, or None when no real probability exists
    model_id       stable identifier written into every result row
    latency_ms     measured wall time for this call
    cost_usd       measured or list-price cost for this call, 0.0 when free

`confidence=None` is a finding, not a failure: the model is *non-delegable*, appears in every
report, and is excluded from coverage. That mirrors `delegation.ChosenConfidence.delegable`.

FAILURE DISCIPLINE
------------------
Two exception types, deliberately distinct, because they need different runner behaviour:

  ModelUnavailable  the model cannot run at all here (no API key, no GPU, no weights).
                    The runner ABORTS and writes no results file. Retrying 83 cases would
                    produce 83 identical errors dressed up as a result.
  ModelError        one case failed (HTTP 429 on that request, unparseable answer). The row is
                    recorded with its error and graded wrong if there is an answer key — the
                    paper's rule: a missing or invalid answer counts as wrong.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

try:  # package import
    from ..delegation import (
        ChosenConfidence,
        probabilistic_confidence,
        rule_scorer_confidence,
    )
except ImportError:  # direct script execution: bootstrap the repo root
    import sys
    from pathlib import Path as _Path

    _here = _Path(__file__).resolve()
    for _parent in _here.parents:
        if (_parent / "_warehouse" / "tools" / "jev" / "delegation.py").exists():
            sys.path.insert(0, str(_parent))
            break
    from _warehouse.tools.jev.delegation import (  # type: ignore[no-redef]
        ChosenConfidence,
        probabilistic_confidence,
        rule_scorer_confidence,
    )

BAKEOFF_VERSION = "jev-bakeoff-1.0.0"

#: Required keys of a `score()` result. Order matters only for printing.
SCORE_FIELDS: tuple[str, ...] = (
    "probabilities",
    "choice",
    "confidence",
    "model_id",
    "latency_ms",
    "cost_usd",
)

#: `confidence_kind` values. `p_chosen_option` is the only kind the threshold rule accepts.
KIND_PROBABILITY = "p_chosen_option"
KIND_RULE = "rule_based_scorer_no_calibrated_probability"
KIND_UNPARSEABLE = "model_returned_no_probability"


class ModelUnavailable(RuntimeError):
    """The model cannot be run in this environment at all. Aborts the bake-off, writes nothing.

    Carries the measured reason and, where it exists, the measurements behind it, so the refusal
    can be argued with instead of taken on faith.
    """

    def __init__(self, model_id: str, reason: str, *, remedy: str = "",
                 measurements: Mapping[str, Any] | None = None):
        self.model_id = model_id
        self.reason = reason
        self.remedy = remedy
        self.measurements = dict(measurements or {})
        text = f"{model_id} is unavailable: {reason}"
        if self.measurements:
            text += f" (measurements: {self.measurements})"
        if remedy:
            text += f". Remedy: {remedy}"
        super().__init__(text)

    def to_dict(self) -> dict[str, Any]:
        return {"model_id": self.model_id, "unavailable": True, "reason": self.reason,
                "remedy": self.remedy, "measurements": dict(self.measurements)}


class ModelError(RuntimeError):
    """One case failed. Recorded against the row; never aborts the run."""

    def __init__(self, model_id: str, message: str, *, case_id: str | None = None):
        self.model_id = model_id
        self.case_id = case_id
        super().__init__(f"{model_id}" + (f" on {case_id}" if case_id else "") + f": {message}")


@dataclass(frozen=True)
class ModelAnswer:
    """A validated `score()` result. Built only through `coerce_answer` so validation is shared."""

    probabilities: dict[str, float]
    choice: str
    confidence: float | None
    model_id: str
    latency_ms: float
    cost_usd: float
    kind: str = KIND_PROBABILITY
    basis: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def delegable(self) -> bool:
        """True only with a real `c(s)`. The single gate the bake-off and delegation.py share."""
        return self.confidence is not None

    @property
    def top_two_margin(self) -> float | None:
        """Diagnostic only. Sorted probabilities; never a probability, never gates anything."""
        ranked = sorted(self.probabilities.values(), reverse=True)
        if len(ranked) < 2:
            return None
        return round(ranked[0] - ranked[1], 6)

    def to_dict(self) -> dict[str, Any]:
        """Exactly `SCORE_FIELDS`, plus the labels a reader needs to not misread them."""
        return {
            "probabilities": dict(self.probabilities),
            "choice": self.choice,
            "confidence": self.confidence,
            "model_id": self.model_id,
            "latency_ms": round(float(self.latency_ms), 3),
            "cost_usd": round(float(self.cost_usd), 8),
            "confidence_kind": self.kind,
            "delegable": self.delegable,
            "top_two_margin": self.top_two_margin,
            "top_two_margin_kind": "diagnostic_only_not_a_probability",
            "basis": self.basis,
        }

    def chosen_confidence(self) -> ChosenConfidence:
        """Project onto the delegation vocabulary. The only place kind is decided."""
        if self.confidence is None:
            return rule_scorer_confidence(
                top_two_margin=self.top_two_margin,
                margin_kind="top_two_probability_mass_margin",
                choice=self.choice,
                basis=self.basis or f"{self.model_id}: no calibrated probability returned",
            )
        return probabilistic_confidence(
            self.confidence,
            choice=self.choice,
            top_two_margin=self.top_two_margin,
            basis=self.basis or f"{self.model_id}: p(chosen option)",
        )


def non_probabilistic_answer(*, choice: str, model_id: str, probabilities: Mapping[str, float] | None = None,
                             latency_ms: float = 0.0, cost_usd: float = 0.0,
                             basis: str = "", kind: str = KIND_RULE,
                             raw: Mapping[str, Any] | None = None) -> ModelAnswer:
    """An answer with a choice and NO probability. The rule scorer's shape; never faked into one."""
    return ModelAnswer(
        probabilities={k: float(v) for k, v in (probabilities or {}).items()},
        choice=str(choice), confidence=None, model_id=model_id,
        latency_ms=latency_ms, cost_usd=cost_usd, kind=kind, basis=basis,
        raw=dict(raw or {}),
    )


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def coerce_answer(result: Any, *, options: Sequence[str], model_id: str | None = None,
                  ) -> ModelAnswer:
    """Validate an adapter's raw result into a `ModelAnswer`.

    Refuses, rather than repairs, anything that would put a non-probability where `c(s)` belongs:

      * `choice` must be one of the offered options (exact match; option ids are opaque);
      * every probability must be finite and in [0, 1] — a 1.7 is a broken model, not a 1.0;
      * probabilities may be empty, but then `confidence` must be None;
      * if `confidence` is absent but a probability for the choice exists, it IS `c(s)` and is
        taken from it (that is the definition, not an inference).
    """
    if isinstance(result, ModelAnswer):
        return result
    if not isinstance(result, Mapping):
        raise ModelError(model_id or "?", f"score() returned {type(result).__name__}, not a mapping")

    missing = [name for name in SCORE_FIELDS if name not in result]
    if missing:
        raise ModelError(model_id or str(result.get("model_id", "?")),
                         f"score() result is missing required field(s): {', '.join(missing)}")

    mid = str(result.get("model_id") or model_id or "?")
    choice = result.get("choice")
    if not isinstance(choice, str) or choice not in options:
        raise ModelError(mid, f"choice {choice!r} is not one of the {len(options)} offered options")

    raw_probs = result.get("probabilities") or {}
    if not isinstance(raw_probs, Mapping):
        raise ModelError(mid, f"probabilities must be a mapping, got {type(raw_probs).__name__}")
    probabilities: dict[str, float] = {}
    for key, value in raw_probs.items():
        if key not in options:
            raise ModelError(mid, f"probability given for {key!r}, which is not an offered option")
        number = _finite(value)
        if number is None:
            raise ModelError(mid, f"probability for {key!r} is not a finite number: {value!r}")
        if not (0.0 <= number <= 1.0):
            raise ModelError(mid, f"probability for {key!r} is outside [0,1]: {number}")
        probabilities[str(key)] = number

    confidence = _finite(result.get("confidence"))
    if confidence is not None and not (0.0 <= confidence <= 1.0):
        raise ModelError(mid, f"confidence is outside [0,1]: {confidence}")
    if confidence is None and choice in probabilities:
        confidence = probabilities[choice]

    latency = _finite(result.get("latency_ms")) or 0.0
    cost = _finite(result.get("cost_usd")) or 0.0
    kind = str(result.get("confidence_kind")
               or (KIND_PROBABILITY if confidence is not None else KIND_UNPARSEABLE))

    return ModelAnswer(
        probabilities=probabilities, choice=choice, confidence=confidence, model_id=mid,
        latency_ms=latency, cost_usd=cost, kind=kind,
        basis=str(result.get("basis", "")), raw=dict(result.get("raw") or {}),
    )


@runtime_checkable
class DecisionModel(Protocol):
    """What the runner needs from a model. Deliberately three methods and no base class.

    `preflight()` is called once, before any case runs, and may raise `ModelUnavailable`. It is
    the difference between "this machine cannot run the 4B" (an answer in milliseconds) and
    "83 timeouts" (an answer in an hour).
    """

    model_id: str
    kind: str  # "jev" | "local_hf" | "rule"

    def preflight(self) -> dict[str, Any]:
        """Report readiness, or raise ModelUnavailable. Must not run a paid call."""
        ...

    def score(self, state: dict, question: str, options: list[str]) -> dict:
        """Answer one case. Exactly `SCORE_FIELDS`, or a mapping `coerce_answer` can validate."""
        ...


class Stopwatch:
    """Measured latency, monotonic. Used by every adapter so latency is never estimated."""

    def __enter__(self) -> "Stopwatch":
        self._start = time.perf_counter()
        self.elapsed_ms = 0.0
        return self

    def __exit__(self, *exc: Any) -> None:
        self.elapsed_ms = (time.perf_counter() - self._start) * 1000.0

    def as_dict(self) -> dict[str, float]:
        return {"latency_ms": round(self.elapsed_ms, 3)}
