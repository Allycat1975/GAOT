"""JEV — the shared, decision-point-agnostic classifier.

Import surface is deliberately small: `classify()` plus the `Decision` record. Callers that
want to persist records use `DecisionLog` or their own ledger (GAOT uses its hash-chained one).

    from _warehouse.tools.jev import classify
    decision = classify("role.select", task_text, {"engine": "gaot_harness"})
    if decision.refused:
        ...  # named reason in decision.refusal_reason; never guess
"""
from .engine import (  # noqa: F401
    CLASSIFIER_VERSION,
    POLICY_VERSION,
    Candidate,
    Decision,
    DecisionLog,
    Registry,
    RegistryError,
    classify,
    capability_match,
)

__all__ = [
    "CLASSIFIER_VERSION",
    "POLICY_VERSION",
    "Candidate",
    "Decision",
    "DecisionLog",
    "Registry",
    "RegistryError",
    "classify",
    "capability_match",
]
