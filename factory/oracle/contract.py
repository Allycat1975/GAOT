"""Verdict contract for the oracle panel — spec §4.

`validate_verdict` grades a plain dict (JSON-shaped) and returns a list of
named violations; an empty list means valid. Plain dicts, not classes, so
every oracle can emit a verdict without importing this module's types.

Fail-closed rules from the spec that are enforced here:

* ``findings[i].location`` is required. A finding without a citation is
  invalid and is reported as such — invented findings are worse than misses
  (spec §4, ADVERSARIAL_REVIEW §1).
* ``confidence`` must be ``None`` unless a calibration id is present. A
  float that looks like a probability and is not one is the JEV failure mode.
* ``identity`` must carry ``signed_by`` + ``signature``; free-text
  ``produced_by`` is not an identity (O-05).
* ``identity.anchored`` and ``identity.mode`` are required, and they must agree:
  a self-digest is a checksum, not an authentication. ``digest-only`` and
  ``unanchored`` are only valid with ``anchored: false``; a ``chain-signed``
  verdict whose signature is its own body digest is rejected outright (O-08).
* ``oracle_class`` is ``model`` or ``deterministic`` and is declared by the
  oracle, so the panel can tell "no model" apart from "duplicate model" (O-07).
* ``model`` is ``null`` exactly when ``oracle_class`` is ``deterministic``. Null on a
  judgement oracle is a verdict that declines to say what it ran on, and a
  deterministic oracle that copies a caller's model binding into its verdict is how a
  callable reached a JSON field and crashed the oracle on 2026-10-27 (spec §4).

Extra keys are tolerated (forward compatible). Required keys are not.
"""
from __future__ import annotations

import hashlib
import json
import re

VERDICT_VALUES = ("pass", "fail", "unsupported", "inconclusive")
# spec §6: any of these blocks the run; no quorum can outvote them.
BLOCKING_VERDICTS = ("fail", "unsupported")
PASS = "pass"
INCONCLUSIVE = "inconclusive"

ORACLE_CLASSES = ("model", "deterministic")

REQUIRED_KEYS = (
    "oracle",
    "mandate_version",
    "prompt_sha256",
    "model",
    "run_id",
    "verdict",
    "claims",
    "findings",
    "falsification_attempts",
    "confidence",
    "oracle_class",
    "identity",
)

MODEL_KEYS = ("provider", "model_id")
IDENTITY_KEYS = ("signed_by", "signature", "anchored", "mode")
IDENTITY_MODES = ("unanchored", "digest-only", "chain-signed")
#: Modes that assert nothing outside the verdict signed it.
UNANCHORED_MODES = ("unanchored", "digest-only")
FINDING_SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
FINDING_REQUIRED = ("severity", "location")
CLAIM_KEYS = ("claim", "source_of_truth", "result", "evidence")
CLAIM_SOURCES = ("provider_api", "git_remote", "fs", "canister", "contract")
CLAIM_RESULTS = ("confirmed", "contradicted", "unavailable")
ATTEMPT_KEYS = ("attack", "outcome")
ATTEMPT_OUTCOMES = ("succeeded", "blocked", "not-attempted")

_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-fA-F]{64}$")


def _non_empty_str(value):
    return isinstance(value, str) and bool(value.strip())


def _check_scalars(d, violations):
    for key in ("oracle", "mandate_version", "run_id"):
        if key in d and not _non_empty_str(d.get(key)):
            violations.append("%s: must be a non-empty string" % key)


def _check_model(d, violations):
    model = d.get("model")
    if model is None:
        # spec §4: `model` is null exactly when the oracle holds no model of its own.
        # Null on a judgement oracle is a verdict that declines to say what it ran on.
        if d.get("oracle_class") == "deterministic":
            return
        violations.append(
            "model: null is only valid for oracle_class 'deterministic'; a model oracle "
            "must declare what it ran on (spec §4/O-07)"
        )
        return
    if not isinstance(model, dict):
        violations.append(
            "model: must be a mapping with provider + model_id (got %s)"
            % type(model).__name__
        )
        return
    for key in MODEL_KEYS:
        if key not in model:
            violations.append("model.%s: required key missing" % key)
        elif not _non_empty_str(model.get(key)):
            violations.append("model.%s: must be a non-empty string" % key)


def _check_prompt_hash(d, violations):
    value = d.get("prompt_sha256")
    if "prompt_sha256" in d and not (
        isinstance(value, str) and _SHA256_RE.match(value)
    ):
        violations.append(
            "prompt_sha256: %r is not a sha256 of the exact prompt used"
            % (value,)
        )


def _check_claims(d, violations):
    claims = d.get("claims")
    if not isinstance(claims, list):
        violations.append(
            "claims: must be a list (got %s)" % type(claims).__name__
        )
        return
    for i, claim in enumerate(claims):
        where = "claims[%d]" % i
        if not isinstance(claim, dict):
            violations.append("%s: not a mapping" % where)
            continue
        for key in CLAIM_KEYS:
            if key not in claim:
                violations.append("%s.%s: required key missing" % (where, key))
        if "source_of_truth" in claim and claim["source_of_truth"] not in CLAIM_SOURCES:
            violations.append(
                "%s.source_of_truth: %r is not one of %s"
                % (where, claim["source_of_truth"], "|".join(CLAIM_SOURCES))
            )
        if "result" in claim and claim["result"] not in CLAIM_RESULTS:
            violations.append(
                "%s.result: %r is not one of %s"
                % (where, claim["result"], "|".join(CLAIM_RESULTS))
            )
        if "evidence" in claim and not _non_empty_str(claim["evidence"]):
            violations.append(
                "%s.evidence: empty — a claim citing no source of truth is "
                "not evidence (O-03)" % where
            )


def _check_attempts(d, violations):
    attempts = d.get("falsification_attempts")
    if not isinstance(attempts, list):
        violations.append(
            "falsification_attempts: must be a list (got %s)"
            % type(attempts).__name__
        )
        return
    for i, attempt in enumerate(attempts):
        where = "falsification_attempts[%d]" % i
        if not isinstance(attempt, dict):
            violations.append("%s: not a mapping" % where)
            continue
        for key in ATTEMPT_KEYS:
            if key not in attempt:
                violations.append("%s.%s: required key missing" % (where, key))
        outcome = attempt.get("outcome")
        if "outcome" in attempt and outcome not in ATTEMPT_OUTCOMES:
            violations.append(
                "%s.outcome: %r is not one of %s"
                % (where, outcome, "|".join(ATTEMPT_OUTCOMES))
            )


def _check_findings(d, violations):
    findings = d.get("findings")
    if not isinstance(findings, list):
        violations.append(
            "findings: must be a list of finding objects (got %s)"
            % type(findings).__name__
        )
        return
    for i, finding in enumerate(findings):
        where = "findings[%d]" % i
        if not isinstance(finding, dict):
            violations.append("%s: not a mapping" % where)
            continue
        for key in FINDING_REQUIRED:
            if key not in finding:
                violations.append(
                    "%s.%s: required key missing — a finding without a citation "
                    "is invalid and must be discarded, not down-weighted"
                    % (where, key)
                )
        location = finding.get("location")
        if "location" in finding and (
            not isinstance(location, str) or not location.strip()
        ):
            violations.append(
                "%s.location: empty or non-string — uncited finding is invalid"
                % where
            )
        severity = finding.get("severity")
        if "severity" in finding and severity not in FINDING_SEVERITIES:
            violations.append(
                "%s.severity: %r is not one of %s"
                % (where, severity, "|".join(FINDING_SEVERITIES))
            )


def _calibration_id(d):
    """A calibration id, if any, from the top level or the model block."""
    for container in (d, d.get("model")):
        if isinstance(container, dict):
            value = container.get("calibration_id")
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _check_confidence(d, violations):
    confidence = d.get("confidence")
    calibrated = _calibration_id(d)
    if confidence is None:
        return
    if not calibrated:
        violations.append(
            "confidence: non-null without a calibration id — a margin is not a "
            "probability; confidence must be null unless calibrated"
        )
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        violations.append(
            "confidence: %r is not a number (bool is not a probability)"
            % (confidence,)
        )
    elif not 0.0 <= float(confidence) <= 1.0:
        violations.append(
            "confidence: %r is outside [0, 1]" % (confidence,)
        )


PLACEHOLDER_VALUES = frozenset(
    {"", "unsigned", "none", "null", "n/a", "na", "todo", "tbd", "-", "?"}
)


def _is_real(value):
    return isinstance(value, str) and value.strip().lower() not in PLACEHOLDER_VALUES


def _check_oracle_class(d, violations):
    value = d.get("oracle_class")
    if "oracle_class" not in d:
        return  # already reported as a missing required key
    if isinstance(value, bool) or value not in ORACLE_CLASSES:
        violations.append(
            "oracle_class: %r is not one of %s — the panel needs to know whether this "
            "oracle has a model at all (O-07)" % (value, "|".join(ORACLE_CLASSES))
        )


def canonical_fingerprint(obj) -> str:
    """sha256 over canonical JSON, byte-identical to the kernel's convention."""
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def body_digest(d) -> str:
    """The digest an oracle would produce over its own verdict body (identity excluded)."""
    return canonical_fingerprint({k: v for k, v in d.items() if k != "identity"})


def _digest_in(signature):
    """The 64-hex digest a signature carries, if it is a digest rather than a signature."""
    if not isinstance(signature, str):
        return None
    text = signature.strip().lower()
    for prefix in ("digest-sha256:", "sha256:"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    return text if re.fullmatch(r"[0-9a-f]{64}", text) else None


def _check_identity(d, violations):
    identity = d.get("identity")
    if not isinstance(identity, dict):
        violations.append(
            "identity: must be a mapping with signed_by + signature + anchored + mode "
            "(got %s)" % type(identity).__name__
        )
        return
    if "produced_by" in identity:
        violations.append(
            "identity.produced_by: free text is not an identity — a verdict "
            "must be signed with a key the oracle does not hold (O-05)"
        )
    for key in IDENTITY_KEYS:
        if key not in identity:
            violations.append("identity.%s: required key missing (O-05/O-08)" % key)
    for key in ("signed_by", "signature"):
        if key in identity and not _is_real(identity.get(key)):
            violations.append(
                "identity.%s: blank or placeholder value %r is not a signature"
                % (key, identity.get(key))
            )

    anchored = identity.get("anchored")
    if "anchored" in identity and not isinstance(anchored, bool):
        violations.append(
            "identity.anchored: %r is not a boolean — 'probably signed' is not an "
            "identity (O-08)" % (anchored,)
        )
    mode = identity.get("mode")
    if "mode" in identity and mode not in IDENTITY_MODES:
        violations.append(
            "identity.mode: %r is not one of %s"
            % (mode, "|".join(IDENTITY_MODES))
        )

    signature = identity.get("signature")
    own_digest = body_digest(d)
    signature_digest = _digest_in(signature)

    if mode in UNANCHORED_MODES and anchored is not False:
        violations.append(
            "identity.anchored: mode %r requires anchored: false — a digest of this "
            "verdict's own body is a checksum, not an authentication (O-08)" % (mode,)
        )
    if mode == "chain-signed":
        if anchored is False:
            violations.append(
                "identity.anchored: mode 'chain-signed' cannot be anchored: false — a "
                "chain signature is the anchor (O-08)"
            )
        if signature_digest is not None and signature_digest == own_digest:
            violations.append(
                "identity.signature: a chain-signed verdict carries its own body digest "
                "(%s) — that is a self-checksum relabelled as a signature, not a second "
                "party (O-05/O-08)" % own_digest[:16]
            )
    elif signature_digest is not None and signature_digest == own_digest \
            and anchored is True:
        violations.append(
            "identity.anchored: this verdict reports anchored: true over its own body "
            "digest — a self-digest must never be reported as anchored (O-08)"
        )


def validate_verdict(d):
    """Return named violations of the spec §4 verdict contract. [] = valid."""
    violations = []
    if not isinstance(d, dict):
        return ["verdict: not a mapping (got %s)" % type(d).__name__]

    for key in REQUIRED_KEYS:
        if key not in d:
            violations.append("%s: required key missing" % key)

    verdict = d.get("verdict")
    if "verdict" in d and verdict not in VERDICT_VALUES:
        violations.append(
            "verdict: %r is not one of %s"
            % (verdict, "|".join(VERDICT_VALUES))
        )

    _check_scalars(d, violations)
    _check_oracle_class(d, violations)
    _check_model(d, violations)
    _check_prompt_hash(d, violations)
    _check_claims(d, violations)
    _check_findings(d, violations)
    _check_attempts(d, violations)
    _check_confidence(d, violations)
    _check_identity(d, violations)

    return violations
