"""Panel runner — spec §2 (composition), §3 (independence), §6 (disagreement).

Oracles are duck-typed and never import this module's types: each one is
either a callable ``oracle(run_dir, context) -> dict`` or an object exposing
``.run(run_dir, context) -> dict``. Verdicts are plain JSON-shaped dicts.

Declarations the runner reads before calling anything:

* ``.oracle_class`` (``"model"`` or ``"deterministic"``). Required: without it
  the panel cannot tell "this oracle has no model" from "this oracle is a
  duplicate model", and the 2026-10-27 review found that conflation refusing
  the whole panel.
* ``.declared_model()`` or ``.model`` or ``.provider`` — what a *model* oracle
  ran on. Deterministic oracles declare ``provider: "deterministic"`` and are
  exempt from the provider count.
* ``.credentials`` / ``.declared_credentials()`` — needed to police O-01.

Two independence rules, and they are not the same kind of rule:

* **Judge ≠ producer (hard block).** ``context["producer"]`` names the worker
  that produced the run; no ``model`` oracle may share its vendor or model family
  (``vendors.provider_families`` — ``deepseek-ai`` and ``DeepSeek-V4`` are the same
  vendor as ``deepseek``, and a family that cannot be derived is a possible
  collision, not a difference). Raised as
  ``ProducerIndependenceError`` before any oracle is invoked. An *undeclared*
  producer is the same refusal, not a warning: a rule that only applies when the
  producer is named is bypassed by leaving the key out. Outside an explicitly
  pre-anchor corpus the panel refuses; inside one it records a named
  ``producer-undeclared`` exemption, because independence is then unverified
  rather than satisfied.
* **Oracle diversity (warning).** Judgement oracles spanning one family are
  recorded on the result, not refused. Different mandates already give different
  views, and one judge family is not a chorus if it is not the producer.

Identity is separate from shape: a verdict whose ``identity.anchored`` is false
carries a checksum, not an authentication, so it is **blocking** unless
``context["pre_anchor"] is True`` — in which case it is recorded as a named
exemption on the result. Today's corpus is pre-anchor; a P0-or-later run is not.

The result is a plain object but ``to_dict()`` returns JSON-shaped data, so
the anchor step can carry it without importing anything here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from factory.oracle import contract
from factory.oracle.vendors import provider_families

PASS = "pass"
BLOCK = "block"
INCONCLUSIVE = "inconclusive"
ORACLE_CLASSES = ("model", "deterministic")
#: Judgement oracles should span at least this many providers. A warning, not a gate.
MIN_PROVIDERS = 2


class PanelRefusal(RuntimeError):
    """The panel refused to run. Named so callers can catch it precisely."""


class HeterogeneityError(PanelRefusal):
    """The panel's composition cannot be established (no oracles, no provider)."""


class UndeclaredOracleClassError(HeterogeneityError):
    """An oracle declares neither ``model`` nor ``deterministic`` (spec O-07)."""


class ProducerIndependenceError(PanelRefusal):
    """A judgement oracle shares the producer's provider — the hard block (O-07)."""


class WriteCredentialError(PanelRefusal):
    """An oracle declared a write path; O-01 is read-only (spec §3)."""


@dataclass
class PanelResult:
    """Outcome of one panel run. Verdicts stay plain dicts."""

    run_id: str = ""
    decision: str = INCONCLUSIVE
    admitted: bool = False
    verdicts: list = field(default_factory=list)
    invalid: list = field(default_factory=list)
    blocking: list = field(default_factory=list)
    providers: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    exemptions: list = field(default_factory=list)
    producer: dict | None = None
    pre_anchor: bool = False
    oracle_classes: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "decision": self.decision,
            "admitted": self.admitted,
            "verdicts": self.verdicts,
            "invalid": self.invalid,
            "blocking": self.blocking,
            "providers": self.providers,
            "reasons": self.reasons,
            "warnings": self.warnings,
            "exemptions": self.exemptions,
            "producer": self.producer,
            "pre_anchor": self.pre_anchor,
            "oracle_classes": self.oracle_classes,
        }


def _oracle_name(oracle, index):
    name = getattr(oracle, "name", None)
    if isinstance(name, str) and name.strip():
        return name
    return "oracle-%d" % index


def _declared_class(oracle):
    """``model`` or ``deterministic``, as the oracle declares it. None = undeclared."""
    for attr in ("oracle_class", "declared_class"):
        value = getattr(oracle, attr, None)
        if value is None:
            continue
        if callable(value):
            try:
                value = value()
            except TypeError:
                continue
        if isinstance(value, str) and value.strip().lower() in ORACLE_CLASSES:
            return value.strip().lower()
    return None


def _declared_model_id(oracle):
    """The model id the oracle declares, or an empty string.

    The model id is not decoration: on a proxy or a multi-vendor host the provider field
    names the HOST (`ollama`, `openrouter`, `together`) and the model id names the vendor
    that actually served the tokens. Reading only the provider let a judge serve the
    producer's own model through a third-party host and pass the independence gate.
    """
    declared = getattr(oracle, "declared_model", None)
    if callable(declared):
        try:
            model = declared()
        except Exception:
            model = None
        if isinstance(model, dict):
            model_id = model.get("model_id")
            if isinstance(model_id, str) and model_id.strip():
                return model_id.strip()
    model = getattr(oracle, "model", None)
    if isinstance(model, dict):
        model_id = model.get("model_id")
        if isinstance(model_id, str) and model_id.strip():
            return model_id.strip()
    return ""


def _declared_provider(oracle):
    declared = getattr(oracle, "declared_model", None)
    if callable(declared):
        model = declared()
        if isinstance(model, dict):
            provider = model.get("provider")
            if isinstance(provider, str) and provider.strip():
                return provider.strip()
    model = getattr(oracle, "model", None)
    if isinstance(model, dict):
        provider = model.get("provider")
        if isinstance(provider, str) and provider.strip():
            return provider.strip()
    provider = getattr(oracle, "provider", None)
    if isinstance(provider, str) and provider.strip():
        return provider.strip()
    return None


def _producer(context):
    """``context["producer"]`` as ``{provider, model_id}``, or None if undeclared."""
    producer = (context or {}).get("producer")
    if not isinstance(producer, dict):
        return None
    provider = producer.get("provider")
    if not isinstance(provider, str) or not provider.strip():
        return None
    return {"provider": provider.strip(), "model_id": producer.get("model_id")}


def _invoke(oracle, run_dir, context):
    runner = getattr(oracle, "run", None)
    if callable(runner):
        return runner(run_dir, context)
    if callable(oracle):
        return oracle(run_dir, context)
    raise TypeError(
        "oracle %r is neither callable nor exposes .run(run_dir, context)"
        % (oracle,)
    )


def _assert_composition(oracles, producer):
    """Structural refusals and the judge≠producer hard block.

    Everything here runs before a single oracle is invoked: an independence
    violation is a refusal, not a finding.
    """
    if not oracles:
        raise HeterogeneityError(
            "refusing to run: the panel has no oracles; a verdict set that cannot be "
            "composed is not a panel (spec §2)"
        )

    undeclared = []
    roster = []
    for index, oracle in enumerate(oracles):
        name = _oracle_name(oracle, index)
        klass = _declared_class(oracle)
        if klass is None:
            undeclared.append(name)
            continue
        if klass == "model":
            provider = _declared_provider(oracle)
            if not provider:
                raise HeterogeneityError(
                    "refusing to run: %s is a model oracle but declares no model.provider; "
                    "a judgement oracle must say what it ran on (spec §2)" % name
                )
            roster.append((name, provider, _declared_model_id(oracle)))

    if undeclared:
        raise UndeclaredOracleClassError(
            "refusing to run: %d of %d oracle(s) declare no oracle_class (%s); without it "
            "the panel cannot tell 'this oracle has no model' from 'this oracle is a "
            "duplicate model' (spec O-07)"
            % (len(undeclared), len(oracles), ", ".join(sorted(undeclared)))
        )

    if producer:
        # Judge != producer is a rule about the vendor and model family, not about the
        # characters in the field: `deepseek-ai`, `deepseek.ai`, `DeepSeek-V4` and
        # `ollama-cloud/deepseek-v4.1-flash` are all DeepSeek judging DeepSeek.
        producer_spelling = producer["provider"]
        producer_families = provider_families(producer_spelling) | \
            provider_families(producer.get("model_id"))

        # An unrecognised spelling is not a different spelling: if the family cannot be
        # derived, the pair cannot be shown to differ, and "cannot be shown to differ"
        # is not "differs". Fail closed rather than admit the judge.
        if not producer_families:
            raise ProducerIndependenceError(
                "refusing to run: the producer's provider %r names no vendor or model "
                "family this panel recognises, so no judgement oracle can be shown to "
                "differ from it; an unrecognised provider is not a different provider, "
                "and judge != producer fails closed (spec O-07)"
                % (producer_spelling,)
            )

        unrecognised = [(name, provider) for name, provider, model_id in roster
                        if not (provider_families(provider) | provider_families(model_id))]
        if unrecognised:
            raise ProducerIndependenceError(
                "refusing to run: %d judgement oracle(s) declare a provider that names no "
                "vendor or model family this panel recognises (%s); such a provider cannot "
                "be shown to differ from the producer's %r, and 'cannot be shown to differ' "
                "is not 'differs' — judge != producer fails closed (spec O-07)"
                % (len(unrecognised),
                   ", ".join("%s=%s" % (name, provider) for name, provider in unrecognised),
                   producer_spelling)
            )

        offenders = []
        for name, provider, model_id in roster:
            # Both halves of what the judge served: the host it called through AND the
            # model that answered. A judge declaring `ollama` / `deepseek-v4.1` is DeepSeek
            # judging DeepSeek, and reading only the provider admitted exactly that.
            judge_families = provider_families(provider) | provider_families(model_id)
            shared = producer_families & judge_families
            if shared:
                offenders.append((name, provider, shared))
        if offenders:
            shared_families = frozenset().union(*(families for _, _, families in offenders))
            raise ProducerIndependenceError(
                "refusing to run: %d judgement oracle(s) share the producer's provider %r "
                "(%s); judge != producer is a hard block, not a preference, and it is "
                "decided on vendor/model family %s rather than on spelling (spec O-07)"
                % (len(offenders), producer_spelling,
                   ", ".join("%s=%s" % (name, provider) for name, provider, _ in offenders),
                   ", ".join(sorted(shared_families)))
            )
    return roster


def _assert_producer_declared(producer, result) -> None:
    """Spec O-07, the omission half: an undeclared producer cannot clear the gate.

    The rule is judge != producer. If the producer is not named, the rule cannot be
    evaluated — and "cannot be evaluated" used to mean "proceeds with a warning", so the
    hard block was bypassed by leaving the key out of the context. Same shape as the
    anchored-identity rule: a block outside an explicitly pre-anchor corpus, a named
    exemption inside it.
    """
    if producer is not None:
        return
    if not result.pre_anchor:
        raise ProducerIndependenceError(
            "refusing to run: context['producer'] was not declared, so judge != producer "
            "cannot be evaluated for this run and the hard block would be bypassed by "
            "omission (spec O-07); declare the worker that produced the run"
        )
    result.exemptions.append({
        "oracle": "*",
        "exemption": "producer-undeclared",
        "reason": "context['producer'] was not declared and the corpus is explicitly "
                  "pre-anchor, so judge != producer (spec O-07) is recorded as a named "
                  "exemption — independence is unverified for this run, not satisfied",
    })


def _diversity_warnings(roster):
    """Diversity across judgement oracles is recorded, never refused (spec O-07)."""
    warnings = []
    if not roster:
        warnings.append({
            "code": "no-judgement-oracle",
            "message": "no oracle_class=model oracle is in this panel; judgement is "
                       "undischarged and a deterministic pass is not a judgement (spec §2)",
        })
        return warnings
    distinct = sorted({provider.strip().lower() for _, provider, _mid in roster})
    if len(distinct) < MIN_PROVIDERS:
        warnings.append({
            "code": "single-judge-family",
            "providers": distinct,
            "oracles": sorted(entry[0] for entry in roster),
            "message": "judgement oracles span %d provider(s) (%s), fewer than the %d that "
                       "would make a chorus impossible; recorded as a warning because the "
                       "hard rule is judge != producer (spec O-07)"
                       % (len(distinct), ", ".join(distinct), MIN_PROVIDERS),
        })
    return warnings


WRITE_SEGMENTS = frozenset({
    "write", "writeonly", "readwrite", "rw", "admin", "push", "delete",
    "modify", "overwrite", "create", "update", "truncate", "put", "patch",
})

_CREDENTIAL_ATTRS = (
    "declared_credentials",
    "credentials",
    "scopes",
    "capabilities",
    "permissions",
)
_WRITE_FLAGS = ("write_credential", "can_write", "writable")
_WRITE_PATHS = ("write_paths", "writable_paths", "writes_to")


def _is_write_token(token):
    lowered = token.strip().lower()
    if not lowered:
        return False
    segments = [s for s in re.split(r"[^a-z0-9]+", lowered) if s]
    return any(segment in WRITE_SEGMENTS for segment in segments)


def _credential_tokens(value):
    """Flatten a credential declaration into scope-like strings."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            if item is True or item is False or item is None:
                continue
            yield from _credential_tokens(item)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from _credential_tokens(item)


def _declared_write_evidence(oracle):
    """Every declaration on the oracle that implies a write path (O-01)."""
    evidence = []
    for attr in _CREDENTIAL_ATTRS:
        declared = getattr(oracle, attr, None)
        if declared is None:
            continue
        if callable(declared):
            try:
                declared = declared()
            except TypeError:
                continue
        for token in _credential_tokens(declared):
            if _is_write_token(token):
                evidence.append(token)
    for attr in _WRITE_FLAGS:
        if getattr(oracle, attr, False) is True:
            evidence.append(attr)
    for attr in _WRITE_PATHS:
        declared = getattr(oracle, attr, None)
        if declared:
            evidence.append("%s=%s" % (attr, declared))
    return evidence


def _assert_read_only(oracles):
    """Spec §3 O-01: no write path to the run directory or the repo."""
    offenders = []
    for index, oracle in enumerate(oracles):
        evidence = _declared_write_evidence(oracle)
        if evidence:
            offenders.append((_oracle_name(oracle, index), evidence))
    if offenders:
        raise WriteCredentialError(
            "refusing to run: oracle(s) declare write access (%s); O-01 requires "
            "read-only credentials — no write path to the run directory or the "
            "repo (spec §3)"
            % "; ".join(
                "%s: %s" % (name, ", ".join(evidence))
                for name, evidence in offenders
            )
        )


def run_panel(oracles, run_dir, context) -> PanelResult:
    """Call every oracle once, validate every verdict, decide fail-closed."""
    oracles = list(oracles)
    context = dict(context or {})
    run_path = Path(run_dir)
    result = PanelResult()

    producer = _producer(context)
    result.producer = producer
    result.pre_anchor = context.get("pre_anchor") is True

    roster = _assert_composition(oracles, producer)
    _assert_read_only(oracles)
    result.warnings = _diversity_warnings(roster)
    _assert_producer_declared(producer, result)
    result.oracle_classes = {
        _oracle_name(oracle, index): _declared_class(oracle)
        for index, oracle in enumerate(oracles)
    }
    result.providers = sorted({entry[1] for entry in roster} - {None})

    collected = []
    for index, oracle in enumerate(oracles):
        name = _oracle_name(oracle, index)
        try:
            raw = _invoke(oracle, run_path, context)
        except Exception as exc:  # noqa: BLE001 - a crash is not a pass
            result.invalid.append({
                "oracle": name,
                "violations": [
                    "oracle raised %s: %s — a crashed oracle is not a pass"
                    % (type(exc).__name__, exc)
                ],
                "run_id": None,
                "raw": None,
            })
            continue
        collected.append((name, _declared_provider(oracle), _declared_class(oracle), raw))

    # Every verdict is validated. Invalid ones are recorded with their
    # violations — never dropped, never counted as a pass (spec §4, §6).
    for declared_name, declared_provider, declared_class, raw in collected:
        violations = contract.validate_verdict(raw)
        if not violations and declared_class and isinstance(raw, dict):
            claimed_class = raw.get("oracle_class")
            if str(claimed_class).strip().lower() != declared_class:
                violations = [
                    "oracle_class: verdict claims %r but the oracle declared %r — the "
                    "panel must know whether this oracle has a model (spec O-07)"
                    % (claimed_class, declared_class)
                ]
        if not violations and declared_provider and isinstance(raw.get("model"), dict):
            claimed = raw["model"].get("provider")
            if isinstance(claimed, str) and \
                    claimed.strip().lower() != declared_provider.lower():
                violations = [
                    "model.provider: verdict claims %r but the oracle declared "
                    "%r — heterogeneity must be real, not declared (spec §2)"
                    % (claimed.strip(), declared_provider)
                ]
        if violations:
            name = declared_name
            if isinstance(raw, dict) and isinstance(raw.get("oracle"), str) \
                    and raw["oracle"].strip():
                name = raw["oracle"].strip()
            result.invalid.append({
                "oracle": name,
                "violations": violations,
                "run_id": raw.get("run_id") if isinstance(raw, dict) else None,
                "raw": raw,
            })
        else:
            result.verdicts.append(raw)

    blocking = [
        {"oracle": entry["oracle"], "verdict": "invalid",
         "run_id": entry["run_id"], "violations": entry["violations"]}
        for entry in result.invalid
    ]
    blocking.extend(
        {"oracle": v.get("oracle"), "verdict": v.get("verdict"),
         "run_id": v.get("run_id")}
        for v in result.verdicts
        if v.get("verdict") in contract.BLOCKING_VERDICTS
    )

    # A digest of the oracle's own verdict is a checksum, not an identity: it is
    # blocking outside an explicitly pre-anchor corpus (spec O-08).
    unanchored = []
    for verdict in result.verdicts:
        identity = verdict.get("identity") if isinstance(verdict.get("identity"), dict) else {}
        if identity.get("anchored") is True:
            continue
        record = {"oracle": verdict.get("oracle"),
                  "mode": identity.get("mode"),
                  "signed_by": identity.get("signed_by")}
        if result.pre_anchor:
            result.exemptions.append(dict(record, **{
                "exemption": "pre-anchor",
                "anchored": False,
                "reason": "identity.anchored is false and the corpus is explicitly "
                          "pre-anchor; recorded as a named exemption, which is not a pass "
                          "and does not anchor anything (spec O-08)",
            }))
            continue
        unanchored.append(dict(record, **{
            "verdict": "unanchored-identity",
            "run_id": verdict.get("run_id"),
            "anchored": False,
            "violations": [
                "identity.anchored is false (mode %r): a digest of the oracle's own "
                "verdict is not an identity, and this run is not pre-anchor (spec O-08)"
                % (identity.get("mode"),)
            ],
        }))
    blocking.extend(unanchored)

    run_ids = sorted({v.get("run_id") for v in result.verdicts if v.get("run_id")})
    cross_run = len(run_ids) > 1

    statuses = {v.get("verdict") for v in result.verdicts}
    reasons = []
    if result.invalid:
        reasons.append(
            "%d verdict(s) invalid and discarded: %s"
            % (len(result.invalid),
               ", ".join(sorted({e["oracle"] for e in result.invalid})))
        )
    blocking_terms = [b for b in blocking
                      if b["verdict"] not in ("invalid", "unanchored-identity")]
    if blocking_terms:
        reasons.append(
            "%d verdict(s) block: %s — no quorum can outvote a fail or unsupported"
            % (len(blocking_terms),
               ", ".join("%s=%s" % (b["oracle"], b["verdict"])
                         for b in blocking_terms))
        )
    if unanchored:
        reasons.append(
            "%d verdict(s) block on an unanchored identity: %s — a self-digest is not a "
            "signature and this run is not pre-anchor (spec O-08)"
            % (len(unanchored),
               ", ".join(sorted(str(b["oracle"]) for b in unanchored)))
        )
    identity_exemptions = [e for e in result.exemptions if e.get("exemption") == "pre-anchor"]
    producer_exemptions = [
        e for e in result.exemptions if e.get("exemption") == "producer-undeclared"
    ]
    if identity_exemptions:
        reasons.append(
            "%d verdict(s) carry a named pre-anchor identity exemption: %s — exempt from "
            "the anchor gate, not from review"
            % (len(identity_exemptions),
               ", ".join(sorted(str(e["oracle"]) for e in identity_exemptions)))
        )
    if producer_exemptions:
        reasons.append(
            "producer-undeclared: judge != producer was not evaluated because "
            "context['producer'] is absent and the corpus is recorded pre-anchor — a named "
            "exemption, not a pass and not independence (spec O-07)"
        )
    if cross_run:
        reasons.append(
            "verdicts span multiple run_ids (%s); cross-run verdicts are not "
            "aggregated" % ", ".join(run_ids)
        )

    if blocking or cross_run:
        result.decision = BLOCK
    elif contract.INCONCLUSIVE in statuses or contract.PASS not in statuses:
        result.decision = INCONCLUSIVE
        reasons.append(
            "inconclusive is a legitimate verdict and is not a pass"
        )
    else:
        result.decision = PASS
        result.admitted = True
        reasons.append("all %d verdicts pass" % len(result.verdicts))

    result.blocking = blocking
    result.reasons = reasons
    result.run_id = run_ids[0] if len(run_ids) == 1 else ""
    return result
