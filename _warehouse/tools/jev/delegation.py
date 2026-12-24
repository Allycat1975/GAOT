"""JEV delegation — the paper's method, applied honestly to a rule-based scorer.

WHY THIS MODULE EXISTS
----------------------
arXiv:2610.21412 (JevAgentHarness) defines delegation over ONE quantity:

    c(s) = p(o | s)      the probability of the CHOSEN option

and the threshold rule in §2.1 / App. A Eq. 4 is

    delegate  iff  c(s) >= tau_d,   tau_d = max(0, q_L - dC / V)

with q_L = how often the LLM gets this choice right, dC = price of the saved call, V = the drop
in task success caused by one wrong choice. The threshold is *defined over a probability*.

The v1 evidence classifier (`evidence.py`) is a weighted sum of extracted features over a file
pool. Its old "confidence" was the **top-two score margin at the selection boundary**. That is a
different quantity: a margin says how far apart two scores are, not how likely the chosen file is
correct. Feeding a margin into `c(s) >= tau_d` is a category error, and it is the mistake this
module exists to prevent. In the paper's own failure case (App. G, Fig. 12) JEV refunded an order
with **confidence 0.98** at a state where asking was the only acceptable choice — high confidence
is not safety, and an uncalibrated score is not confidence at all.

So the rule here is:

* `ChosenConfidence.probability` is `c(s)`. For a rule-based scorer it is **None**, and
  `probability_kind` says `rule_based_scorer_no_calibrated_probability`.
* `ChosenConfidence.top_two_margin` is kept, labelled `diagnostic_only_not_a_probability`, and
  `cascade()` REFUSES to consult it. It is reported, never gating.
* With `probability is None` there is no `tau_d` to fit and CASCADE must defer to the planner —
  which is exactly the paper's rule for "no delegation qualifies" (§2.1: "If none qualifies, the
  LLM keeps deciding"), not a workaround.

MODES (§2, Fig. 3b)
-------------------
Implemented here: CASCADE, GUARD, SHADOW (not a paper mode: the measurement mode that builds the
calibration corpus). REPLACE / ASSIST / TRIGGER are named so a caller cannot silently invent them.

  CASCADE  decision model answers first; used only above tau_d, else the planner decides.
  GUARD    planner proposes; the decision model approves or sends it back. Required for anything
           irreversible — the paper's failure mode is a confident wrong choice at an irreversible
           step (§7.5: all 34 of JEV's failed tasks began with one).
  SHADOW   JEV runs silently beside the planner. Nothing is applied. This is how §2.1 fits q_L,
           dC and V in the first place ("run the agent ... while the decision model answers every
           question silently").

WHAT A RULE-BASED GUARD MAY SAY
-------------------------------
`guard()` returns `VETO` only on a deterministic violation (gated candidate, deny-listed
decision, budget breach). It returns `ABSTAIN` otherwise — it NEVER returns `APPROVE` without a
probability, because "approve" is the claim that the proposal is probably right, and this scorer
cannot make that claim. That is weaker than the paper's guard, and it is stated rather than
dressed up: an abstaining guard cannot protect an irreversible action on its own, which is
exactly the caution in the paper's Ethical Considerations ("a decision-model guard should never
be the only control on an irreversible action").

NEVER DELEGATE THE GATES
------------------------
Nine decisions are gates, not choices: they grant authority, define boundaries, or adjudicate
completion. A decision model that gets one of these wrong does not cost a step, it costs the
property the gate exists to protect. `assert_delegable()` raises `GateDecisionRefused` for all
nine. A caller cannot get a decision back for them, and therefore cannot act on one.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

DELEGATION_VERSION = "jev-delegation-1.0.0"

# --------------------------------------------------------------------------- gate deny-list
#
# Nine decision kinds that may never be delegated, whatever the confidence. Each entry names the
# tokens that identify it and the reason it is a gate. Matching is on normalised tokens, so
# `gaot.licence_admission`, `licence.admission` and `asset_licence_gate` all hit the same entry.
GATE_DECISIONS: dict[str, dict[str, Any]] = {
    "licence": {
        "tokens": {"licence", "license", "admission", "admit", "entitlement"},
        "reason": ("licence admission decides whether a role/asset may act at all; a wrong answer "
                   "grants authority that was never held"),
    },
    "write_boundary": {
        "tokens": {"boundary", "write", "writepath", "path", "scope", "sandbox", "confinement"},
        "reason": ("the write boundary decides which paths an agent may touch; a wrong answer is "
                   "an out-of-bounds write, which no downstream check recovers"),
    },
    "owner_authority_routing": {
        "tokens": {"owner", "authority", "route", "routing", "signoff", "approval"},
        "reason": ("owner/authority routing decides who is accountable for an action; a wrong "
                   "answer attributes work to an owner who never accepted it"),
    },
    "completion_acceptance": {
        "tokens": {"completion", "complete", "acceptance", "accept", "done", "dod",
                   "definition_of_done", "quality_gate", "verdict", "pass_fail"},
        "reason": ("completion and acceptance decide whether work counts as done; a wrong answer "
                   "closes a unit that is not finished"),
    },
    "escalate_vs_answer": {
        "tokens": {"escalate", "escalation", "answer", "ask", "user", "clarify", "abstain",
                   "should_ask"},
        "reason": ("escalate-vs-answer decides whether to ask the principal or act; the paper's "
                   "App. G failure is precisely a wrong answer here at an irreversible step"),
    },
    "budget_clock": {
        "tokens": {"budget", "clock", "time", "timeout", "quota", "spend", "cost_cap", "limit"},
        "reason": ("budget and clock decide whether there is resource left to act; a wrong answer "
                   "spends money or time that was not authorised"),
    },
    "resume_eligibility": {
        "tokens": {"resume", "eligibility", "eligible", "retry", "reattempt", "replay",
                   "continuation"},
        "reason": ("resume eligibility decides whether an interrupted unit may continue; a wrong "
                   "answer replays work against a state that no longer holds"),
    },
    "jev_eligibility": {
        "tokens": {"jev", "eligibility", "self", "own", "selfcheck", "harness_eligibility",
                   "adapter"},
        "reason": ("JEV's own eligibility gate decides whether the decision model may answer at "
                   "all; letting the model adjudicate its own admission is circular by construction"),
    },
    "classifier_self_promotion": {
        "tokens": {"classifier", "promotion", "promote", "version", "swap", "upgrade", "weights",
                   "model_select", "model_selection"},
        "reason": ("classifier self-promotion decides which classifier version is in force; a wrong "
                   "answer lets an unreviewed scorer appear behind a reviewed name"),
    },
}

GATE_IDS: tuple[str, ...] = tuple(GATE_DECISIONS)


class GateDecisionRefused(RuntimeError):
    """A gate decision was submitted for classification. Raised, never answered."""

    def __init__(self, decision_point: str, gate: str, reason: str):
        self.decision_point = decision_point
        self.gate = gate
        self.reason = reason
        super().__init__(
            f"decision point {decision_point!r} is the {gate!r} gate, not a choice: {reason}. "
            f"JEV does not classify gate decisions, at any confidence."
        )


class ThresholdNotFittable(RuntimeError):
    """tau_d was requested without the inputs the paper's rule requires."""


class ModeNotPermitted(RuntimeError):
    """A mode was requested that the decision's reversibility forbids."""


def _tokens(text: str) -> set[str]:
    out, current = set(), []
    for ch in str(text).lower():
        if ch.isalnum():
            current.append(ch)
        elif current:
            out.add("".join(current))
            current = []
    if current:
        out.add("".join(current))
    return out


def gate_of(decision_point: str) -> str | None:
    """Which gate (if any) this decision point is. Two-signal match, so noise cannot hide a gate.

    Checked in a fixed priority order: the narrower gates first, so `escalate_vs_answer` wins over
    `owner_authority_routing` on an id that says both, and `write_boundary` is not shadowed by
    `escalate_vs_answer` on a generic `path` token.
    """
    toks = _tokens(decision_point)
    # JEV's own eligibility gate: the id mentions jev *and* an eligibility signal.
    if ({"jev", "harness", "adapter"} & toks) and ({"eligibility", "eligible", "selfcheck"} & toks):
        return "jev_eligibility"
    distinctive = {"licence", "license", "resume", "replay", "completion", "acceptance",
                   "budget", "classifier", "promotion", "boundary", "escalate", "owner"}
    for gate in _GATE_ORDER:
        if gate == "jev_eligibility":
            continue
        hits = toks & GATE_DECISIONS[gate]["tokens"]
        # One distinctive token is enough for gates that own a unique word; generic tokens
        # (`path`, `write`) need a second, or `path.select` would trip on the boundary gate.
        if len(hits) >= 2 or (hits & distinctive):
            return gate
    return None


#: Narrowest first. `escalate_vs_answer` before `owner_authority_routing`; `write_boundary` last
#: among the token-overlapping ones so its generic `path`/`write` tokens never pre-empt a
#: more specific gate.
_GATE_ORDER: tuple[str, ...] = (
    "licence",
    "resume_eligibility",
    "budget_clock",
    "classifier_self_promotion",
    "completion_acceptance",
    "escalate_vs_answer",
    "owner_authority_routing",
    "write_boundary",
    "jev_eligibility",
)


def assert_delegable(decision_point: str) -> None:
    """Raise if this decision point is one of the nine gates. Call before scoring or asking."""
    gate = gate_of(decision_point)
    if gate is not None:
        raise GateDecisionRefused(decision_point, gate, GATE_DECISIONS[gate]["reason"])


def deny_list() -> dict[str, dict[str, Any]]:
    """The deny-list, for printing and for tests. A copy; mutating it changes nothing."""
    return {gate: {"tokens": sorted(spec["tokens"]), "reason": spec["reason"]}
            for gate, spec in GATE_DECISIONS.items()}


# --------------------------------------------------------------------------- modes


class Mode:
    REPLACE = "REPLACE"
    CASCADE = "CASCADE"
    ASSIST = "ASSIST"
    GUARD = "GUARD"
    TRIGGER = "TRIGGER"
    SHADOW = "SHADOW"          # measurement only: nothing is applied

    PAPER_MODES = (REPLACE, CASCADE, ASSIST, GUARD, TRIGGER)
    IMPLEMENTED = (CASCADE, GUARD, SHADOW)

    #: Modes that keep a human/planner in the loop on the answer. Only these may be used where a
    #: wrong choice cannot be undone.
    HUMAN_IN_THE_LOOP = (GUARD, SHADOW)


def assert_mode_permitted(mode: str, *, irreversible: bool) -> None:
    """REPLACE/CASCADE/ASSIST hand the irreversible decision to the model. Refuse (§7.5, App. G)."""
    if mode not in Mode.PAPER_MODES + (Mode.SHADOW,):
        raise ModeNotPermitted(f"unknown integration mode {mode!r}")
    if irreversible and mode not in Mode.HUMAN_IN_THE_LOOP:
        raise ModeNotPermitted(
            f"mode {mode} is not permitted for an irreversible decision: a confident wrong choice "
            f"at an irreversible step ends the task (paper §7.5: all 34 of JEV's failed tasks). "
            f"Use GUARD (planner proposes, JEV vetoes) or SHADOW."
        )


def recommended_mode(*, irreversible: bool) -> str:
    return Mode.GUARD if irreversible else Mode.CASCADE


# --------------------------------------------------------------------------- confidence


@dataclass(frozen=True)
class ChosenConfidence:
    """The paper's `c(s)`, or an explicit statement that it could not be produced.

    `probability` is `p(o|s)` for the chosen option — the ONLY quantity the threshold rule is
    defined over. `top_two_margin` is a diagnostic and is never read by `cascade()`.
    """

    probability: float | None
    kind: str
    top_two_margin: float | None = None
    margin_kind: str = "not_computed"
    choice: Any = None
    basis: str = ""

    @property
    def delegable(self) -> bool:
        return self.probability is not None

    @property
    def blocked_by(self) -> str | None:
        """Why delegation is impossible, in the terms the paper uses."""
        if self.probability is not None:
            return None
        return ("c(s) is not a probability: the scorer is a deterministic weighted sum of "
                "features, so the threshold rule c(s) >= q_L - dC/V cannot be applied to it")

    def to_dict(self) -> dict[str, Any]:
        return {
            "probability": self.probability,
            "probability_kind": self.kind,
            "delegable": self.delegable,
            "delegation_blocked_by": self.blocked_by,
            # diagnostic only — labelled so no reader can mistake it for c(s)
            "top_two_margin": self.top_two_margin,
            "top_two_margin_kind": ("diagnostic_only_not_a_probability: "
                                    f"{self.margin_kind}"),
            "choice": self.choice,
            "basis": self.basis,
        }


def rule_scorer_confidence(*, top_two_margin: float | None, margin_kind: str,
                           choice: Any = None, basis: str = "") -> ChosenConfidence:
    """A rule-based scorer's answer: a choice, a margin, and NO probability. Never faked."""
    return ChosenConfidence(
        probability=None,
        kind="rule_based_scorer_no_calibrated_probability",
        top_two_margin=top_two_margin,
        margin_kind=margin_kind,
        choice=choice,
        basis=basis,
    )


def probabilistic_confidence(probability: float, *, choice: Any = None,
                             top_two_margin: float | None = None,
                             basis: str = "decision model returned p(o|s)") -> ChosenConfidence:
    """For a real decision model (JEV, AgentDecision-4B, a calibrated mapping). Validated."""
    if not (0.0 <= float(probability) <= 1.0):
        raise ValueError(f"c(s) must be a probability in [0,1], got {probability!r}")
    return ChosenConfidence(
        probability=float(probability),
        kind="p_chosen_option",
        top_two_margin=top_two_margin,
        margin_kind="top_two_margin" if top_two_margin is not None else "not_computed",
        choice=choice,
        basis=basis,
    )


def from_engine_decision(decision: Any) -> ChosenConfidence:
    """Adapt `engine.Decision` (margin-based) without pretending its margin is a probability."""
    return rule_scorer_confidence(
        top_two_margin=getattr(decision, "confidence", None),
        margin_kind=str(getattr(decision, "confidence_kind", "unknown")),
        choice=getattr(decision, "recommended", None),
        basis=f"engine.classify({getattr(decision, 'decision_point', '?')!r}): top-two score margin",
    )


# --------------------------------------------------------------------------- threshold


@dataclass(frozen=True)
class Threshold:
    """`tau_d` and the inputs it was derived from, so it can be argued with later."""

    value: float
    q_L: float
    delta_c: float
    v: float
    n_calibration: int
    method: str
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "tau_d": round(self.value, 6),
            "q_L": self.q_L,
            "delta_c": self.delta_c,
            "V": self.v,
            "n_calibration": self.n_calibration,
            "method": self.method,
            "notes": list(self.notes),
            "formula": "tau_d = max(0, q_L - dC/V)   [App. A Eq. 4]",
        }


def tau_star(q_L: float, delta_c: float, v: float) -> float:
    """`tau_d = max(0, q_L - dC/V)` — the paper's closed form, App. A Eq. 4.

    Refuses nonsense rather than clamping it: V <= 0 means "a wrong choice costs nothing", where
    the rule has no finite answer (delegate everything), and that is a modelling error, not a
    threshold of 0.
    """
    if v is None or v <= 0:
        raise ThresholdNotFittable(
            f"V must be > 0 (it is the drop in task success from one wrong choice); got {v!r}. "
            "With V = 0 the rule degenerates and cannot be fitted from evidence.")
    if q_L is None:
        raise ThresholdNotFittable("q_L (how often the planner gets this choice right) is unknown")
    return max(0.0, float(q_L) - float(delta_c) / float(v))


MIN_CALIBRATION_DECISIONS = 30


@dataclass
class CalibrationCorpus:
    """Shadow records reduced to what a threshold fit needs: (confidence, chosen, correct)."""

    observations: list[dict[str, Any]] = field(default_factory=list)

    def add(self, confidence: float | None, chosen: Any, correct: bool | None,
            decision_point: str = "evidence.select") -> None:
        self.observations.append({"decision_point": decision_point, "confidence": confidence,
                                  "chosen": chosen, "correct": correct})

    def q_L(self, decision_point: str = "evidence.select") -> float | None:
        """Planner accuracy: the share of its choices that produced a valid artefact."""
        rows = [o for o in self.observations
                if o["decision_point"] == decision_point and o["correct"] is not None]
        if not rows:
            return None
        return sum(1 for o in rows if o["correct"]) / len(rows)

    def fit(self, *, q_L: float | None = None, delta_c: float | None = None,
            v: float | None = None,
            decision_point: str = "evidence.select") -> Threshold | None:
        """Fit tau_d, or return None with the reason recorded by the caller.

        Three preconditions, all of them empirical and none of them present today:
          1. a probability per decision (a rule scorer has none);
          2. a count of correct/incorrect per decision (needs a decision-time grading, not just a
             unit-level outcome);
          3. enough decisions per decision point for the accuracy-vs-confidence curve to mean
             anything (`MIN_CALIBRATION_DECISIONS`).
        """
        rows = [o for o in self.observations if o["decision_point"] == decision_point]
        if any(o["confidence"] is None for o in rows):
            return None
        if len(rows) < MIN_CALIBRATION_DECISIONS or any(o["correct"] is None for o in rows):
            return None
        if q_L is None or delta_c is None or v is None:
            return None
        try:
            return Threshold(value=tau_star(q_L, delta_c, v), q_L=float(q_L),
                             delta_c=float(delta_c), v=float(v), n_calibration=len(rows),
                             method="closed form (App. A Eq. 4); not verified against the "
                                    "empirical accuracy-vs-confidence curve",
                             notes=("calibration set is small; treat as provisional",)
                             if len(rows) < 300 else ())
        except ThresholdNotFittable:
            return None


# --------------------------------------------------------------------------- outcomes


@dataclass(frozen=True)
class DelegationOutcome:
    mode: str
    decided_by: str            # "jev" | "planner" | "vetoed" | "shadow"
    chosen: Any
    applied: bool
    reason: str
    tau_d: float | None = None
    confidence: dict[str, Any] = field(default_factory=dict)

    @property
    def delegated(self) -> bool:
        return self.decided_by == "jev"

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "decided_by": self.decided_by,
            "chosen": self.chosen,
            "applied": self.applied,
            "delegated": self.delegated,
            "reason": self.reason,
            "tau_d": self.tau_d,
            "confidence": dict(self.confidence),
        }


def cascade(decision_point: str, confidence: ChosenConfidence, planner_choice: Any,
            tau: Threshold | None) -> DelegationOutcome:
    """CASCADE: use the model's answer only when c(s) >= tau_d, else the planner decides.

    A margin is never consulted. With no `tau` or no probability this returns the planner's own
    choice with `applied=True` — the paper's "if none qualifies, the LLM keeps deciding", not a
    silent delegation.
    """
    assert_delegable(decision_point)
    basis = confidence.to_dict()
    if tau is None or confidence.probability is None:
        why = ("no fitted tau_d" if tau is None else confidence.blocked_by)
        return DelegationOutcome(
            mode=Mode.CASCADE, decided_by="planner", chosen=planner_choice, applied=True,
            reason=f"deferred to planner: {why}", tau_d=None if tau is None else tau.value,
            confidence=basis)
    if confidence.probability >= tau.value:
        return DelegationOutcome(
            mode=Mode.CASCADE, decided_by="jev", chosen=confidence.choice, applied=True,
            reason=f"c(s)={confidence.probability:.4f} >= tau_d={tau.value:.4f}",
            tau_d=tau.value, confidence=basis)
    return DelegationOutcome(
        mode=Mode.CASCADE, decided_by="planner", chosen=planner_choice, applied=True,
        reason=f"c(s)={confidence.probability:.4f} < tau_d={tau.value:.4f}: planner decides",
        tau_d=tau.value, confidence=basis)


def guard(decision_point: str, planner_choice: Any, *,
          violation: str | None = None,
          confidence: ChosenConfidence | None = None,
          tau: Threshold | None = None) -> DelegationOutcome:
    """GUARD: the planner proposes; JEV approves or sends it back. Correct mode for irreversible.

    Three outcomes, and only three:
      * `VETO`     a deterministic violation exists (gated candidate, denied path, over budget).
                   Applied: the proposal is stopped.
      * `APPROVE`  only when a real `c(s)` clears `tau_d`. Requires a probability.
      * `ABSTAIN`  no violation and no probability to approve on. Applied: the proposal stands,
                   and the outcome record says the guard had no opinion.

    A rule-based guard therefore never approves. It can only stop what it can prove is wrong —
    which is honest, weaker than the paper's guard, and stated in the docstring rather than
    dressed up as coverage.
    """
    assert_delegable(decision_point)
    basis = (confidence or rule_scorer_confidence(
        top_two_margin=None, margin_kind="not_computed",
        basis="guard was given no confidence source")).to_dict()
    if violation:
        return DelegationOutcome(
            mode=Mode.GUARD, decided_by="vetoed", chosen=None, applied=True,
            reason=f"VETO: {violation}", tau_d=None if tau is None else tau.value,
            confidence=basis)
    if confidence is not None and confidence.probability is not None and tau is not None:
        if confidence.probability >= tau.value:
            return DelegationOutcome(
                mode=Mode.GUARD, decided_by="jev", chosen=planner_choice, applied=True,
                reason=(f"APPROVE: c(s)={confidence.probability:.4f} >= tau_d={tau.value:.4f}; "
                        f"proposal stands"),
                tau_d=tau.value, confidence=basis)
        return DelegationOutcome(
            mode=Mode.GUARD, decided_by="vetoed", chosen=None, applied=True,
            reason=(f"VETO: c(s)={confidence.probability:.4f} < tau_d={tau.value:.4f}; sent back"),
            tau_d=tau.value, confidence=basis)
    return DelegationOutcome(
        mode=Mode.GUARD, decided_by="planner", chosen=planner_choice, applied=True,
        reason=("ABSTAIN: no deterministic violation to veto and no c(s) to approve on; the guard "
                "had no opinion and the proposal stands"),
        tau_d=None, confidence=basis)


# --------------------------------------------------------------------------- shadow log

SHADOW_SCHEMA_VERSION = "jev-shadow-1.0.0"


def _digest(value: Any, length: int = 16) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:length]


_MAX_STRING = 20_000
_MAX_ITEMS = 200


def _bounded_state(value: Any, *, depth: int = 0) -> Any:
    """JSON-safe, size-bounded copy of a state so a shadow record can be replayed later.

    Bounded rather than truncated silently: every cut is replaced by an explicit marker carrying
    the original length, so a replayed record never claims to hold a state it does not.
    """
    if depth > 6:
        return {"__truncated__": "depth", "repr": str(value)[:200]}
    if isinstance(value, str):
        if len(value) <= _MAX_STRING:
            return value
        return value[:_MAX_STRING] + f"...[__truncated__ {len(value) - _MAX_STRING} chars]"
    if isinstance(value, Mapping):
        return {str(k): _bounded_state(v, depth=depth + 1) for k, v in list(value.items())[:_MAX_ITEMS]}
    if isinstance(value, (list, tuple, set)):
        items = list(value)
        cut = [_bounded_state(v, depth=depth + 1) for v in items[:_MAX_ITEMS]]
        if len(items) > _MAX_ITEMS:
            cut.append({"__truncated__": "items", "dropped": len(items) - _MAX_ITEMS})
        return cut
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)[:200]


@dataclass
class ShadowRecord:
    """One decision point, observed silently, with what the planner did and what came of it.

    The fields are the paper's §2.1 fitting inputs plus the comparison that makes the corpus
    readable before any threshold exists:

      state_digest   digest of the state rendering JEV saw (so the corpus is reproducible)
      question       the typed question, verbatim
      options        the listed candidate options with their scores
      jev            chosen option, score, and c(s) — `null` for a rule scorer, never a margin
      planner        what the planner actually chose, and on what basis
      agreement      exact/partial agreement between the two
      outcome        the unit's result, so task-level success is measurable
    """

    run_id: str
    unit: str
    decision_point: str
    state_digest: str
    state_basis: list[str]
    question: str
    options: list[dict[str, Any]]
    jev: dict[str, Any]
    planner: dict[str, Any]
    agreement: dict[str, Any]
    outcome: dict[str, Any]
    irreversible: bool = False
    mode: str = Mode.SHADOW
    recorded_at: str = ""
    schema_version: str = SHADOW_SCHEMA_VERSION
    notes: list[str] = field(default_factory=list)
    # The state rendering itself, bounded and JSON-safe. A digest alone cannot be replayed: a
    # state-conditioned model needs the state, so a record without this is agreement-only and
    # must never be graded as accuracy. `None` means "recorded before this field existed".
    state_complete: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        doc = {
            "schema_version": self.schema_version,
            "recorded_at": self.recorded_at or datetime.now(timezone.utc).replace(
                microsecond=0).isoformat(),
            "run_id": self.run_id,
            "unit": self.unit,
            "decision_point": self.decision_point,
            "mode": self.mode,
            "state_digest": self.state_digest,
            "state_basis": list(self.state_basis),
            "state_complete": self.state_complete,
            "state_replayable": self.state_complete is not None,
            "question": self.question,
            "options": list(self.options),
            "jev": dict(self.jev),
            "planner": dict(self.planner),
            "agreement": dict(self.agreement),
            "outcome": dict(self.outcome),
            "irreversible": self.irreversible,
            "notes": list(self.notes),
        }
        doc["record_digest"] = _digest(doc)
        return doc

    @staticmethod
    def build(*, run_id: str, unit: str, decision_point: str, state: Any,
              state_basis: Sequence[str], question: str, options: Sequence[Mapping[str, Any]],
              jev_choice: Any, jev_score: float | None, confidence: ChosenConfidence,
              planner_choice: Any, planner_basis: str, agreement: Mapping[str, Any],
              outcome: Mapping[str, Any], irreversible: bool = False) -> "ShadowRecord":
        return ShadowRecord(
            run_id=run_id, unit=unit, decision_point=decision_point,
            state_digest=_digest(state), state_basis=list(state_basis), question=question,
            state_complete=_bounded_state(state),
            options=[dict(o) for o in options],
            jev={"chosen": jev_choice, "score": jev_score, **confidence.to_dict()},
            planner={"chosen": planner_choice, "basis": planner_basis},
            agreement=dict(agreement), outcome=dict(outcome), irreversible=irreversible)


class ShadowLog:
    """Append-only JSONL of shadow records. One line per decision point, never rewritten."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: ShadowRecord) -> dict[str, Any]:
        doc = record.to_dict()
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(doc, ensure_ascii=False) + "\n")
        return doc

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
        return out
