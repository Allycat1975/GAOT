"""The three adapters. Each one states what it can and cannot supply before it is asked.

    typesafe_jev         typesafe/jev-1.14 over the OpenRouter alpha decision endpoint (needs a key)
    agentdecision_local  JevAgentHarness/AgentDecision-4B served locally (needs a GPU or 6+ GB RAM)
    rule_scorer          our existing evidence scorer as the zero-cost baseline (needs nothing)

Imported lazily by `runner.build_models` so a missing optional dependency in one adapter cannot
stop another from running.
"""
from .agentdecision_local import AgentDecisionLocalModel, Hardware, assess, probe_hardware  # noqa: F401
from .rule_scorer import RuleScorerModel  # noqa: F401
from .typesafe_jev import TypeSafeJevModel, build_request_body, systemone_model  # noqa: F401

__all__ = [
    "TypeSafeJevModel", "systemone_model", "build_request_body",
    "AgentDecisionLocalModel", "Hardware", "assess", "probe_hardware",
    "RuleScorerModel",
]
