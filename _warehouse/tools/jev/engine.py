"""JEV — a shared, decision-point-agnostic classifier for the Genesis system.

WHAT THIS IS
------------
JEV is a *pattern*, not a three-level ladder. Any point in the system where (a) a named
question is asked, (b) the options form a bounded candidate set, and (c) the answer is worth
recording as evidence, can be declared as a JEV decision point in
`_warehouse/config/jev_decision_points.json` and served by this one engine.

A decision point is declared, not coded:

    {decision_point_id, question, candidate_source, gates[], weights[], fallback}

`engine.select`, `role.select` and `skill.select` are three *instances* of the pattern. So is
`gaot.licence_admission` (a mirror of GAOT's existing P7 gate) and `gaot.owner_route` (a mirror
of the owner routing registry). Adding a sixth — which evidence files to include, which model,
whether to escalate, which of N projects — is a JSON entry plus a candidate list, not a code
change. This module contains no branch on the word "level", "engine", "role" or "skill".

WHAT THIS IS NOT — read before trusting a number
-------------------------------------------------
v1 is **rule-based weighted scoring over a declared candidate set**. It is NOT a learned model,
not a probability, and not an LLM. Nothing here is trained, and nothing here adapts at runtime.

* `confidence` is **the margin between the top two scores**, nothing else. It is not a
  probability that the recommendation is correct. With fewer than two eligible candidates no
  margin exists, so `confidence` is `None` and `confidence_kind` says why. A fabricated number
  would be worse than a missing one.
* Gates are deterministic and are applied **before** scoring. A gated-out candidate can never be
  recommended however high it would score. Scoring only ever orders the survivors.
* `classifier_version` and `policy_version` are in every record because a future learned
  classifier must not silently replace this one. A replacement is a new version, published and
  reviewed; it is never a quiet swap behind the same name.
* A refusal is a valid answer. When the engine cannot decide it returns `refused=True` with a
  named `refusal_reason`, and never picks a candidate "to be helpful".

The engine writes no state of its own. It returns a `Decision`; persisting it (GAOT's
hash-chained ledger, GENIE's `route_recommendations`) is the caller's job. JEV recommends and
records. It never executes, grants authority, or changes policy.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

CLASSIFIER_VERSION = "jev-rules-1.0.0"
POLICY_VERSION = "jev-policy-1.0.0"

WAREHOUSE_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = WAREHOUSE_ROOT / "config"
DECISION_POINTS_PATH = CONFIG_DIR / "jev_decision_points.json"
CANDIDATES_PATH = CONFIG_DIR / "jev_candidates.json"

DEFAULT_CONFIDENCE_FLOOR = 0.05
UNKNOWN_SUCCESS_PRIOR = 0.5  # an unmeasured candidate is neither rewarded nor punished

HEALTH_SCORE = {"healthy": 1.0, "degraded": 0.5, "unknown": 0.25, "unhealthy": 0.0}

# Tokens too common to carry routing signal. Deliberately small and boring: this is not NLP.
STOPWORDS = frozenset("""
a an and are as at be been by can could do does for from has have how in into is it its
may must not of on or our should so than that the their them then there these this to
was we were what when where which while who why will with within without you your
unit work write read file files directory docs task report ensure
""".split())


# --------------------------------------------------------------------------- data shapes


@dataclass(frozen=True)
class Candidate:
    """One option in a bounded candidate set."""

    id: str
    capabilities: tuple[str, ...] = ()
    health: str = "unknown"
    cost_hint: float = 0.5
    authority_required: bool = False
    licence_state: str = "FULL"
    availability: bool = True
    success_rate: float | None = None
    declared_by: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @staticmethod
    def from_dict(raw: Mapping[str, Any]) -> "Candidate":
        return Candidate(
            id=str(raw["id"]),
            capabilities=tuple(str(c) for c in raw.get("capabilities") or ()),
            health=str(raw.get("health", "unknown")),
            cost_hint=float(raw.get("cost_hint", 0.5)),
            authority_required=bool(raw.get("authority_required", False)),
            licence_state=str(raw.get("licence_state", "FULL")),
            availability=bool(raw.get("availability", True)),
            success_rate=(None if raw.get("success_rate") is None else float(raw["success_rate"])),
            declared_by=tuple(str(d) for d in raw.get("declared_by") or ()),
            metadata={**dict(raw.get("metadata") or {}),
                      **({"identity_capabilities": list(raw["identity_capabilities"])}
                         if raw.get("identity_capabilities") else {})},
        )


@dataclass(frozen=True)
class Rejection:
    candidate: str
    gate: str
    reason: str


@dataclass
class Decision:
    """The record shape every JEV produces, whatever it was asked.

    Same shape for 'which engine', 'which avatar', 'which evidence file', 'which model',
    'escalate or not'. A reader of evidence should never need to know which decision point
    produced a record in order to read it.
    """

    decision_point: str
    question: str
    task_digest: str
    candidates_evaluated: list[str]
    recommended: str | None
    alternatives: list[dict[str, Any]]
    confidence: float | None
    confidence_kind: str
    policy_version: str
    classifier_version: str
    decided_at: str
    refused: bool = False
    refusal_reason: str | None = None
    rejected: list[dict[str, str]] = field(default_factory=list)
    weights: dict[str, float] = field(default_factory=dict)
    scores: dict[str, float] = field(default_factory=dict)
    fallback_used: bool = False
    context_digest: str | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def ok(self) -> bool:
        return not self.refused and self.recommended is not None


# --------------------------------------------------------------------------- registry


class RegistryError(RuntimeError):
    pass


def _load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RegistryError(f"registry file missing: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RegistryError(f"registry file is not valid JSON: {path}: {exc}") from exc


class Registry:
    """Decision points and candidate sets, both loaded from JSON.

    `candidate_source` is `"<file>#<selector>"`, resolved relative to the config directory.
    The selector names a key in that file whose value is a list of candidate dicts. Resolution
    is generic: a new candidate pool is a new list, not a new class.
    """

    def __init__(self, decision_points_path: Path | None = None,
                 candidates_path: Path | None = None):
        self.decision_points_path = Path(decision_points_path or DECISION_POINTS_PATH)
        self.candidates_path = Path(candidates_path or CANDIDATES_PATH)
        self._dp_doc = _load_json(self.decision_points_path)
        self._cand_doc = _load_json(self.candidates_path)
        for doc, path in ((self._dp_doc, self.decision_points_path),
                          (self._cand_doc, self.candidates_path)):
            if doc.get("version") != 1:
                raise RegistryError(f"{path.name}: unsupported registry version {doc.get('version')!r}")

    # -- decision points ---------------------------------------------------
    @property
    def policy_version(self) -> str:
        return str(self._dp_doc.get("policy_version", POLICY_VERSION))

    @property
    def classifier_version(self) -> str:
        return str(self._cand_doc.get("classifier_version", CLASSIFIER_VERSION))

    def decision_points(self) -> list[dict[str, Any]]:
        return list(self._dp_doc.get("decision_points") or [])

    def decision_point(self, decision_point_id: str) -> dict[str, Any]:
        for spec in self.decision_points():
            if spec.get("decision_point_id") == decision_point_id:
                return spec
        known = ", ".join(str(s.get("decision_point_id")) for s in self.decision_points())
        raise KeyError(f"unknown decision point {decision_point_id!r}; declared: {known}")

    # -- candidates --------------------------------------------------------
    def candidates(self, source: str) -> list[Candidate]:
        if "#" not in source:
            raise RegistryError(f"candidate_source must be '<file>#<selector>', got {source!r}")
        filename, selector = source.split("#", 1)
        # Resolved beside the candidate file that declared it, not against a global config dir:
        # a decision point must be able to point at its own pool, including in a test fixture.
        path = (self.candidates_path.parent / filename)
        doc = self._cand_doc if path.resolve() == self.candidates_path.resolve() else _load_json(path)
        raw = doc
        for part in selector.split("."):
            if not isinstance(raw, dict) or part not in raw:
                raise RegistryError(f"candidate_source {source!r}: selector {part!r} not found")
            raw = raw[part]
        if not isinstance(raw, list):
            raise RegistryError(f"candidate_source {source!r} must resolve to a list")
        return [Candidate.from_dict(item) for item in raw]


# --------------------------------------------------------------------------- features


def _tokens(text: str) -> list[str]:
    words = [w for w in re.split(r"[^a-z0-9]+", str(text).lower()) if len(w) >= 3]
    return [w for w in words if w not in STOPWORDS]


def _digest(text: str, length: int = 16) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:length]


def capability_match(task: str, capabilities: Iterable[str],
                     idf: Mapping[str, float] | None = None,
                     denominator: float | None = None) -> float:
    """Weighted recall of task tokens covered by the candidate's declared capabilities, 0..1.

    Deterministic token overlap. Multi-word capabilities count phrase hits as well as their
    component words, so `"ip access"` matches a path containing both tokens.

    When an `idf` map is supplied, a token that only one candidate declares is worth more than a
    token that all of them declare. This is not learning: the weights are computed from this
    candidate set at call time by a fixed formula (smoothed inverse document frequency), so the
    same pool always yields the same number. Without it, tokens every candidate shares ("ceo",
    "genesis") dominate and every score collapses into a tie.
    """
    task_tokens = _tokens(task)
    if not task_tokens:
        return 0.0
    cap_words: set[str] = set()
    phrases: list[str] = []
    for cap in capabilities:
        phrase = " ".join(_tokens(cap))
        if not phrase:
            continue
        phrases.append(phrase)
        cap_words.update(phrase.split(" "))
    if not cap_words:
        return 0.0
    matched = {token for token in task_tokens if token in cap_words}
    if idf and denominator:
        # Denominator is the IDF mass of the task tokens the WHOLE surviving pool knows about,
        # not just this candidate's. Normalising per-candidate made a role that matched one
        # common word ("review") score 1.0 while a role that matched four rare words scored less.
        score = sum(idf.get(token, 0.0) for token in matched) / denominator
    else:
        score = len(matched) / len(task_tokens)
    joined = " " + " ".join(_tokens(task)) + " "
    for phrase in phrases:
        if " " in phrase and phrase in joined:
            score = min(1.0, score + 0.05)  # small, explicit bonus for an exact multiword hit
    return round(min(1.0, score), 6)


def _idf(terms: Iterable[str], candidates: Iterable[Candidate]) -> dict[str, float]:
    """Smoothed IDF over the surviving candidate set. Fixed formula, no tuning, no training."""
    pool = list(candidates)
    counts: dict[str, int] = {}
    for token in set(terms):
        counts[token] = sum(1 for cand in pool
                            if token in {w for cap in cand.capabilities for w in _tokens(cap)})
    n = max(1, len(pool))
    return {token: round(math.log((n + 1) / (df + 1)) + 1.0, 6)
            for token, df in counts.items()}


def _feature(name: str, cand: Candidate, task: str, context: Mapping[str, Any],
             idf: Mapping[str, float] | None = None, denominator: float | None = None) -> float:
    if name == "capability":
        return capability_match(task, cand.capabilities, idf, denominator)
    if name == "identity":
        # What the candidate IS, as opposed to what it can borrow. A developer that lists the
        # security skill is not the security role; separating identity terms from declared skills
        # stops a shared skill name from deciding an identity question.
        terms = cand.metadata.get("identity_capabilities") or []
        return capability_match(task, terms, idf, denominator)
    if name == "health":
        return HEALTH_SCORE.get(cand.health, 0.0)
    if name == "cost":
        return round(1.0 - max(0.0, min(1.0, cand.cost_hint)), 6)
    if name == "success":
        return UNKNOWN_SUCCESS_PRIOR if cand.success_rate is None else max(0.0, min(1.0, cand.success_rate))
    if name == "affinity":
        role = str(context.get("role") or "")
        return 1.0 if role and role in cand.declared_by else 0.0
    if name == "specificity":
        # How much of the *matched* signal is specific rather than generic: longest single
        # matched capability word over the longest capability word the candidate declares.
        task_tokens = set(_tokens(task))
        lengths = [len(w) for cap in cand.capabilities for w in _tokens(cap) if w in task_tokens]
        if not lengths:
            return 0.0
        longest = max((len(w) for cap in cand.capabilities for w in _tokens(cap)), default=1)
        return round(max(lengths) / max(1, longest), 6)
    raise RegistryError(f"unknown scoring feature {name!r}")


# --------------------------------------------------------------------------- gates


def _gate(gate: Mapping[str, Any], cand: Candidate, context: Mapping[str, Any]) -> Rejection | None:
    """Return a Rejection when the candidate must not be considered, else None.

    Gate names deliberately mirror `genie/services/jev_policy.py` so the two systems reject for
    the same stated reasons: unavailable, unhealthy, outside_scope, authority_required, plus
    licence_not_full, which GENIE's policy does not carry but GAOT's P7 does.
    """
    name = gate.get("gate")
    if name == "availability":
        return None if cand.availability else Rejection(cand.id, name, "unavailable")
    if name == "health":
        allowed = gate.get("allowed") or ["healthy"]
        if cand.health in allowed:
            return None
        return Rejection(cand.id, name, f"unhealthy ({cand.health} not in {allowed})")
    if name == "licence":
        required = gate.get("required_state", "FULL")
        if cand.licence_state == required:
            return None
        return Rejection(cand.id, name, f"licence_not_full ({cand.licence_state} != {required})")
    if name == "authority":
        if not cand.authority_required or context.get("authorised") is True:
            return None
        return Rejection(cand.id, name, "authority_required")
    if name == "scope":
        wanted = str(context.get(gate.get("context_key", "scope")) or "").strip().lower()
        scopes = tuple(str(s).lower() for s in (cand.metadata.get("scopes") or ()))
        if not wanted or not scopes or wanted in scopes:
            return None
        return Rejection(cand.id, name, f"outside_scope ({wanted} not in {list(scopes)})")
    if name == "context_match":
        field_name = gate["context_field"]
        wanted = context.get(field_name)
        actual = cand.metadata.get(gate.get("candidate_field", field_name))
        if wanted is None or wanted == "" or actual == wanted:
            return None
        return Rejection(cand.id, name, f"context_mismatch ({field_name}={wanted!r}, candidate={actual!r})")
    raise RegistryError(f"unknown gate {name!r}")


# --------------------------------------------------------------------------- classify


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def classify(decision_point: str, task: str, context: Mapping[str, Any] | None = None,
             registry: Registry | None = None,
             decision_points_path: Path | None = None,
             candidates_path: Path | None = None) -> Decision:
    """Ask one decision point one question. Deterministic; returns a record, never raises on data.

    Parameters
    ----------
    decision_point
        Declared id, e.g. `role.select`. Must exist in the decision-point registry.
    task
        The question in plain language — the task text, the path, the thing being classified.
    context
        Facts the gates are allowed to consume: `engine`, `role`, `scope`, `authorised`, ...
        Anything not present is treated as unknown and gates fail closed where they can.
    """
    context = dict(context or {})
    reg = registry or Registry(decision_points_path, candidates_path)
    base = dict(
        decision_point=decision_point,
        question="",
        task_digest=_digest(task),
        candidates_evaluated=[],
        recommended=None,
        alternatives=[],
        confidence=None,
        confidence_kind="not_computed",
        policy_version=reg.policy_version,
        classifier_version=reg.classifier_version,
        decided_at=_now(),
        context_digest=_digest(json.dumps(context, sort_keys=True, default=str)),
    )

    # -- the decision point itself is the first thing that can be wrong
    try:
        spec = reg.decision_point(decision_point)
    except KeyError as exc:
        return Decision(**{**base, "refused": True, "refusal_reason": "unknown_decision_point",
                           "notes": [str(exc)]})

    base["question"] = str(spec.get("question", ""))
    weights = {str(k): float(v) for k, v in (spec.get("weights") or {}).items()}
    total_weight = round(sum(weights.values()), 6)
    if not weights or abs(total_weight - 1.0) > 1e-6:
        return Decision(**{**base, "refused": True, "refusal_reason": "invalid_decision_point",
                           "weights": weights,
                           "notes": [f"weights must be present and sum to 1.0, got {total_weight}"]})

    # -- candidate set
    source = str(spec.get("candidate_source", ""))
    try:
        pool = reg.candidates(source)
    except RegistryError as exc:
        return Decision(**{**base, "refused": True, "refusal_reason": "candidate_source_unavailable",
                           "weights": weights, "notes": [str(exc)]})

    static = spec.get("candidate_filter") or {}
    candidates = [c for c in pool
                  if all(c.metadata.get(k, c.__dict__.get(k)) == v for k, v in static.items())]
    base["candidates_evaluated"] = [c.id for c in candidates]

    # -- deterministic gates, before any scoring exists to override them
    gates = list(spec.get("gates") or [])
    survivors: list[Candidate] = []
    rejected: list[Rejection] = []
    for cand in candidates:
        for gate in gates:
            rejection = _gate(gate, cand, context)
            if rejection is not None:
                rejected.append(rejection)
                break
        else:
            survivors.append(cand)

    base["rejected"] = [asdict(r) for r in rejected]

    if not survivors:
        fallback = spec.get("fallback") or {}
        if fallback.get("policy") == "declared_candidate" and fallback.get("when") == "no_eligible" \
                and fallback.get("candidate"):
            chosen = str(fallback["candidate"])
            return Decision(**{**base, "recommended": chosen, "weights": weights,
                               "fallback_used": True, "confidence_kind": "fallback_declared",
                               "notes": [f"no candidate passed the gates; declared fallback {chosen!r}"]})
        return Decision(**{**base, "refused": True, "refusal_reason": "no_eligible_candidate",
                           "weights": weights,
                           "notes": ["every candidate was rejected by a deterministic gate"]})

    # -- weighted scoring over survivors only
    task_tokens = _tokens(task)
    idf = denominator = None
    if "capability" in weights:
        idf = _idf(task_tokens, survivors)
        vocab = {word for cand in survivors for cap in cand.capabilities for word in _tokens(cap)}
        denominator = sum(idf.get(token, 0.0) for token in task_tokens if token in vocab) or None
    scored: dict[str, float] = {}
    features: dict[str, dict[str, float]] = {}
    for cand in survivors:
        parts = {name: _feature(name, cand, task, context, idf, denominator) for name in weights}
        features[cand.id] = parts
        scored[cand.id] = round(sum(weights[name] * parts[name] for name in weights), 6)

    ranked = sorted(survivors, key=lambda c: (-scored[c.id], c.id))
    top = ranked[0]

    def reason(cand: Candidate) -> str:
        parts = features[cand.id]
        return ", ".join(f"{name}={parts[name]:.3f}" for name in weights)

    alternatives = [
        {"candidate": c.id, "rank": i + 1, "score": scored[c.id], "reason": reason(c)}
        for i, c in enumerate(ranked[1:])
    ]

    # -- declared fallback when nothing in this pool carries any signal at all
    fallback = spec.get("fallback") or {}
    if fallback.get("policy") == "declared_candidate" and fallback.get("when") == "top_score_is_zero" \
            and fallback.get("candidate") and scored[top.id] == 0.0:
        chosen = str(fallback["candidate"])
        return Decision(**{**base, "recommended": chosen, "alternatives": alternatives,
                           "weights": weights, "scores": scored, "fallback_used": True,
                           "confidence": None, "confidence_kind": "fallback_declared",
                           "notes": [f"no candidate scored above zero; declared fallback {chosen!r}"]})

    confidence: float | None
    if len(ranked) >= 2:
        margin = round(scored[ranked[0].id] - scored[ranked[1].id], 6)
        confidence = margin
        confidence_kind = "top_two_score_margin"
    else:
        margin = None
        confidence = None
        confidence_kind = "single_eligible_candidate"

    floor = spec.get("min_margin")
    refused = False
    refusal_reason = None
    notes: list[str] = []
    if floor is not None and margin is not None and margin < float(floor):
        if spec.get("refuse_on_low_margin", False):
            refused = True
            refusal_reason = "ambiguous_below_min_margin"
            notes.append(f"top-two margin {margin} < required {floor}")
        else:
            notes.append(f"low_margin: {margin} < {floor} (advisory decision point, not refused)")

    return Decision(**{**base, "recommended": top.id, "alternatives": alternatives,
                       "confidence": confidence, "confidence_kind": confidence_kind,
                       "weights": weights, "scores": scored, "refused": refused,
                       "refusal_reason": refusal_reason, "notes": notes})


class DecisionLog:
    """Append-only JSONL evidence sink. No hashing: chain integrity belongs to the caller.

    GAOT chains these records into its hash-chained ledger; GENIE stores them in
    `route_recommendations`. This class exists so a caller without a ledger can still leave a
    readable trail, and it never rewrites or truncates.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def append(self, decision: Decision) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(decision.to_dict(), sort_keys=True) + "\n")
        return self.path
