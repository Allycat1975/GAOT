"""Disagreement handling — spec §6.

Two oracles returning different terminal verdicts on the same run escalate to
the Guardian. Never averaged, never decided by majority: averaging is how a
real finding gets laundered into a comfortable middle.

`inconclusive` is a legitimate verdict but it is not a terminal position, so it
is never a pass and never by itself a disagreement — the panel decision is
`inconclusive`, which is not an admission.

Everything returned is traceable: every party is an
``{"oracle", "verdict", "run_id"}`` triple copied from an input verdict.
"""
from __future__ import annotations

from factory.oracle import contract

PARTY_KEYS = ("oracle", "verdict", "run_id")


def _check_inputs(verdicts):
    """Fail closed on anything that cannot be read as a verdict on one run."""
    for index, v in enumerate(verdicts):
        if not isinstance(v, dict):
            raise ValueError(
                "verdicts[%d]: not a mapping (got %s)" % (index, type(v).__name__)
            )
        if v.get("verdict") not in contract.VERDICT_VALUES:
            raise ValueError(
                "verdicts[%d]: %r is not one of %s"
                % (index, v.get("verdict"), "|".join(contract.VERDICT_VALUES))
            )
    run_ids = sorted({v.get("run_id") for v in verdicts})
    if len(run_ids) > 1:
        raise ValueError(
            "verdicts span multiple run_ids (%s); disagreement is only defined "
            "within one run" % ", ".join(str(r) for r in run_ids)
        )


def _terminal_parties(verdicts):
    return [
        {"oracle": v.get("oracle"), "verdict": v.get("verdict"),
         "run_id": v.get("run_id")}
        for v in verdicts
        if v.get("verdict") in contract.BLOCKING_VERDICTS
        or v.get("verdict") == contract.PASS
    ]


def classify_disagreement(verdicts):
    """Classify a set of verdicts as escalation or not, naming the parties."""
    verdicts = list(verdicts)
    _check_inputs(verdicts)
    parties = _terminal_parties(verdicts)
    positions = {p["verdict"] for p in parties}
    abstentions = len(verdicts) - len(parties)

    if len(positions) > 1:
        detail = "; ".join(
            "%s: %s" % (position, ", ".join(
                sorted(p["oracle"] for p in parties if p["verdict"] == position)))
            for position in sorted(positions)
        )
        return {
            "escalate": True,
            "reason": "terminal verdicts disagree (%s) — escalated to the "
                      "Guardian; never averaged, never decided by majority"
                      % detail,
            "parties": parties,
        }

    if not positions:
        return {
            "escalate": False,
            "reason": "no terminal verdicts: %d oracle(s) returned inconclusive, "
                      "which is a legitimate verdict and is not a pass"
                      % abstentions,
            "parties": [],
        }

    position = positions.pop()
    if abstentions:
        return {
            "escalate": False,
            "reason": "no terminal disagreement: %d oracle(s) %s, %d returned "
                      "inconclusive — not a pass, and not a disagreement to "
                      "escalate" % (len(parties), position, abstentions),
            "parties": [],
        }

    return {
        "escalate": False,
        "reason": "unanimous %s across %d oracle(s)" % (position, len(parties)),
        "parties": [],
    }
