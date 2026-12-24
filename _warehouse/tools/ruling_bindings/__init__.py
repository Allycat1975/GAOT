"""Ruling bindings: make "this control carries its ruling" checkable.

The tool reports; it does not edit the kernel. ``check(repo_root)`` returns a
report with four named outcomes, two of them errors:

    marker_without_node    error    a ``RULING:`` marker names a non-existent node
    node_without_code      error    a node's declared bind points at gone code
    binding_undeclared     warning  a strength >= 9 control node declares no binds
    control_without_ruling warning  an inventoried control site has no marker

Run it from the command line::

    python cli.py check <repo-root> [--json] [--ignore GLOB] [--controls controls.json]
"""

from __future__ import annotations

try:  # pragma: no cover - package import path
    from .check import (
        BINDING_UNDECLARED,
        CONTROL_WITHOUT_RULING,
        ERROR,
        MARKER_WITHOUT_NODE,
        NODE_WITHOUT_CODE,
        OUTCOMES,
        WARNING,
        Finding,
        Report,
        check,
    )
except ImportError:  # pragma: no cover - flat-directory import path
    from check import (  # type: ignore
        BINDING_UNDECLARED,
        CONTROL_WITHOUT_RULING,
        ERROR,
        MARKER_WITHOUT_NODE,
        NODE_WITHOUT_CODE,
        OUTCOMES,
        WARNING,
        Finding,
        Report,
        check,
    )

__all__ = [
    "BINDING_UNDECLARED",
    "CONTROL_WITHOUT_RULING",
    "ERROR",
    "MARKER_WITHOUT_NODE",
    "NODE_WITHOUT_CODE",
    "OUTCOMES",
    "WARNING",
    "Finding",
    "Report",
    "check",
]
