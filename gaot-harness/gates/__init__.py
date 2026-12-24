"""Pure gate logic extracted from the GAOT-1 kernel (``runner.py``).

Import surface for the harness service. Nothing here performs I/O beyond path
arithmetic, so a gate decision can be evaluated, unit-tested and replayed without a
workspace, a subprocess or a model call.
"""

from .gates import (  # noqa: F401
    NO_TELEMETRY_MARKER,
    Spend,
    _normalise_entries,
    budget_gate,
    budget_ok,
    classify,
    completion_gate,
    decode_cost_meter_check,
    diff_snapshot,
    ignore_concurrent,
    licence_gate,
    outside_boundary,
    output_contract_check,
    parse_licences,
    parse_markers,
    persist_decision,
    usage_receipt,
)

__all__ = [
    "_normalise_entries",
    "parse_licences",
    "licence_gate",
    "diff_snapshot",
    "outside_boundary",
    "ignore_concurrent",
    "Spend",
    "NO_TELEMETRY_MARKER",
    "decode_cost_meter_check",
    "budget_ok",
    "budget_gate",
    "completion_gate",
    "classify",
    "parse_markers",
    "output_contract_check",
    "persist_decision",
    "usage_receipt",
]
