"""The bake-off rig: one `DecisionModel` interface, three adapters, a scoring runner.

    from _warehouse.tools.jev.bakeoff import run, build_models, load_cases

The point of the rig is a single question: which decision model may be delegated to, and at what
`tau_d`? `delegation.py` owns that vocabulary; this package measures against it and never invents
a second one. A model that cannot return `p(o|s)` comes out with `confidence=None`, coverage 0.0,
and a line in the report saying it cannot be delegated to at any threshold.

Nothing here needs a key to be exercised: `tests/test_bakeoff.py` runs the whole pipeline against
fake models, and the two real adapters fail loudly in milliseconds without credentials.
"""
from .metrics import (  # noqa: F401
    accuracy,
    accuracy_at_coverage,
    comparison,
    coverage,
    expected_calibration_error,
    mean_overconfidence,
    summarise,
)
from .protocol import (  # noqa: F401
    BAKEOFF_VERSION,
    SCORE_FIELDS,
    DecisionModel,
    ModelAnswer,
    ModelError,
    ModelUnavailable,
    coerce_answer,
)
from .runner import BakeoffAborted, build_models, load_cases, run  # noqa: F401

__all__ = [
    "BAKEOFF_VERSION", "SCORE_FIELDS", "DecisionModel", "ModelAnswer", "ModelError",
    "ModelUnavailable", "coerce_answer", "run", "build_models", "load_cases", "BakeoffAborted",
    "accuracy", "accuracy_at_coverage", "coverage", "expected_calibration_error",
    "mean_overconfidence", "comparison", "summarise",
]
