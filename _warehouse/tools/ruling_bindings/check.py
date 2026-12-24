"""Check that rulings and controls point at each other, in both directions.

RULING: rulings-must-be-findable-in-code-2026-10-27

Four named outcomes, from that ruling:

``marker_without_node``   (error)   a ``RULING:`` marker names a node that does not exist
``node_without_code``     (error)   a node declares a bind whose path or symbol is gone
``binding_undeclared``    (warning) a strength >= 9 node looks like it binds a control
                                   but declares no binds and is not excluded
``control_without_ruling``(warning) a site listed in ``controls.json`` has no marker

None of this edits the kernel. It reports; a human decides.

Undiscoverable by design: which control sites exist. ``control_without_ruling``
needs an explicit inventory (``controls.json``) because "is this line a control?"
is not decidable from the text, and a tool that guessed would be the next audit
that mistakes a control for a defect.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

try:  # importable both as a package and as a flat script directory
    from . import markers, nodes
except ImportError:  # pragma: no cover - flat-script path
    import markers  # type: ignore
    import nodes  # type: ignore

MARKER_WITHOUT_NODE = "marker_without_node"
NODE_WITHOUT_CODE = "node_without_code"
BINDING_UNDECLARED = "binding_undeclared"
CONTROL_WITHOUT_RULING = "control_without_ruling"

OUTCOMES: Tuple[str, ...] = (
    MARKER_WITHOUT_NODE,
    NODE_WITHOUT_CODE,
    BINDING_UNDECLARED,
    CONTROL_WITHOUT_RULING,
)

ERROR = "error"
WARNING = "warning"

SEVERITY = {
    MARKER_WITHOUT_NODE: ERROR,
    NODE_WITHOUT_CODE: ERROR,
    BINDING_UNDECLARED: WARNING,
    CONTROL_WITHOUT_RULING: WARNING,
}

TOOL_DIR = Path(__file__).resolve().parent
DEFAULT_EXCLUSIONS_PATH = TOOL_DIR / "bindings_exclusions.json"
DEFAULT_CONTROLS_PATH = TOOL_DIR / "controls.json"

#: Pass to `check` to get the seeded default for that file.
DEFAULT = object()

_UNSET = DEFAULT


@dataclass(frozen=True)
class Finding:
    outcome: str
    severity: str
    node: str
    path: str
    line: int
    detail: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome,
            "severity": self.severity,
            "node": self.node,
            "path": self.path,
            "line": self.line,
            "detail": self.detail,
        }

    def __str__(self) -> str:
        where = f"{self.path}:{self.line}" if self.path else "-"
        target = f" [{self.node}]" if self.node else ""
        return f"[{self.outcome}] {where}{target} — {self.detail}"


@dataclass(frozen=True)
class Report:
    repo_root: str = ""
    findings: Tuple[Finding, ...] = ()
    notes: Tuple[str, ...] = ()
    node_count: int = 0
    marker_count: int = 0
    files_scanned: int = 0

    def by_outcome(self, outcome: str) -> Tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.outcome == outcome)

    @property
    def errors(self) -> Tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.severity == ERROR)

    @property
    def warnings(self) -> Tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.severity == WARNING)

    @property
    def ok(self) -> bool:
        """True when nothing is an error. Warnings do not fail the check."""
        return not self.errors

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repo_root": self.repo_root,
            "node_count": self.node_count,
            "marker_count": self.marker_count,
            "files_scanned": self.files_scanned,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "ok": self.ok,
            "outcomes": {
                outcome: [f.as_dict() for f in self.by_outcome(outcome)]
                for outcome in OUTCOMES
            },
            "notes": list(self.notes),
        }

    def render(self) -> str:
        lines = [
            f"RULING BINDINGS — {self.repo_root}",
            f"  scanned {self.files_scanned} source files, "
            f"found {self.marker_count} marker(s), "
            f"loaded {self.node_count} decision node(s)",
            "",
        ]
        for title, group in (("ERRORS", self.errors), ("WARNINGS", self.warnings)):
            detail = {outcome: len(self.by_outcome(outcome)) for outcome in OUTCOMES if SEVERITY[outcome] == (ERROR if title == "ERRORS" else WARNING)}
            summary = ", ".join(f"{name}={count}" for name, count in detail.items())
            lines.append(f"{title} ({len(group)}) {summary}")
            if not group:
                lines.append("  none")
            for finding in group:
                lines.append(f"  {finding}")
            lines.append("")
        if self.notes:
            lines.append(f"NOTES ({len(self.notes)})")
            for note in self.notes:
                lines.append(f"  {note}")
            lines.append("")
        lines.append(
            f"SUMMARY: {len(self.errors)} error(s), {len(self.warnings)} warning(s) — "
            f"{'PASS' if self.ok else 'FAIL'}"
        )
        return "\n".join(lines)


def check(
    repo_root: str | Path,
    *,
    decisions_dir: str | Path | None = None,
    exclusions_path: Any = _UNSET,
    controls_path: Any = _UNSET,
    ignore: Sequence[str] | None = None,
) -> Report:
    """Run all four outcomes against `repo_root`.

    `ignore` is a list of fnmatch patterns for files that deliberately contain
    the marker form but are not control sites (test fixtures).
    """
    root = Path(repo_root)
    if not root.is_dir():
        raise FileNotFoundError(f"not a directory: {root}")

    notes: List[str] = []
    if exclusions_path is _UNSET:
        exclusions_path = DEFAULT_EXCLUSIONS_PATH if DEFAULT_EXCLUSIONS_PATH.is_file() else None
    if controls_path is _UNSET:
        controls_path = DEFAULT_CONTROLS_PATH if DEFAULT_CONTROLS_PATH.is_file() else None

    directory = Path(decisions_dir) if decisions_dir is not None else nodes.default_decisions_dir(root)
    node_list = nodes.load_node_files(directory, root)
    node_map: Dict[str, nodes.DecisionNode] = {}
    for node in node_list:
        if node.name in node_map and node_map[node.name].path != node.path:
            notes.append(
                f"duplicate node name '{node.name}': "
                f"{node_map[node.name].path} and {node.path} (using {node.path})"
            )
        node_map[node.name] = node

    scan = markers.scan_tree(root, ignore=ignore)
    findings: List[Finding] = []

    # 1. A marker that names nothing.
    for marker in scan.markers:
        if marker.node in node_map:
            continue
        findings.append(
            Finding(
                outcome=MARKER_WITHOUT_NODE,
                severity=SEVERITY[MARKER_WITHOUT_NODE],
                node=marker.node,
                path=marker.path,
                line=marker.line,
                detail=f"marker names a node that does not exist: {marker.node}",
            )
        )

    # 2. A declared bind that points at code that is gone.
    for node in node_list:
        for binding in node.binds:
            resolved, detail = nodes.resolve_binding(root, binding)
            if resolved:
                continue
            findings.append(
                Finding(
                    outcome=NODE_WITHOUT_CODE,
                    severity=SEVERITY[NODE_WITHOUT_CODE],
                    node=node.name,
                    path=binding.path,
                    line=binding.line,
                    detail=detail,
                )
            )

    # 3. A high-strength control node that declares no bind.
    exclusions, exclusion_notes = _load_exclusions(exclusions_path)
    notes.extend(exclusion_notes)
    for node in node_list:
        if not node.is_high_strength or node.declares_binds:
            continue
        if node.name in exclusions:
            continue
        reasons = nodes.control_indicators(node)
        if not reasons:
            continue
        findings.append(
            Finding(
                outcome=BINDING_UNDECLARED,
                severity=SEVERITY[BINDING_UNDECLARED],
                node=node.name,
                path=node.path,
                line=1,
                detail=(
                    f"strength {node.strength} node looks like it binds a control "
                    f"({', '.join(reasons)}) but declares no binds and has no exclusion"
                ),
            )
        )
    for name in exclusions:
        if name not in node_map:
            notes.append(f"exclusion for '{name}' matches no decision node; stale entry")

    # 4. An inventoried control site with no marker.
    controls, control_notes = _load_controls(controls_path)
    notes.extend(control_notes)
    marked_files = {marker.path for marker in scan.markers}
    for control in controls:
        path = control["path"]
        if not (root / path).is_file():
            notes.append(f"controls.json lists '{path}', which does not exist")
            continue
        if path in marked_files:
            continue
        where = f"{path}:{control['line']}" if control.get("line") else path
        findings.append(
            Finding(
                outcome=CONTROL_WITHOUT_RULING,
                severity=SEVERITY[CONTROL_WITHOUT_RULING],
                node=control.get("symbol") or control.get("name") or "",
                path=path,
                line=int(control.get("line") or 0),
                detail=f"listed control has no RULING marker: {where}",
            )
        )

    return Report(
        repo_root=str(root),
        findings=tuple(findings),
        notes=tuple(notes),
        node_count=len(node_map),
        marker_count=len(scan.markers),
        files_scanned=scan.files_scanned,
    )


def _read_json(path: str | Path | None) -> Tuple[Any, List[str], List[str]]:
    """Return (payload, notes, errors). Never raises on bad input."""
    notes: List[str] = []
    if path is None:
        return None, notes, ["<unset>"]
    target = Path(path)
    if not target.is_file():
        notes.append(f"{target.name} not found at {target}; nothing to apply")
        return None, notes, ["missing"]
    try:
        return json.loads(target.read_text(encoding="utf-8")), notes, []
    except (OSError, ValueError) as exc:
        notes.append(f"{target.name} could not be read ({exc}); nothing applied")
        return None, notes, ["invalid"]


def _load_exclusions(path: str | Path | None) -> Tuple[Dict[str, str], List[str]]:
    payload, notes, _ = _read_json(path)
    if payload is None:
        return {}, notes
    if not isinstance(payload, dict):
        notes.append("bindings_exclusions.json must be an object of node name -> reason; ignored")
        return {}, notes
    exclusions: Dict[str, str] = {}
    for name, reason in payload.items():
        if not isinstance(reason, str) or not reason.strip():
            notes.append(f"exclusion for '{name}' has no reason string; ignored")
            continue
        exclusions[str(name)] = reason.strip()
    return exclusions, notes


def _load_controls(path: str | Path | None) -> Tuple[List[Dict[str, Any]], List[str]]:
    if path is None:
        return [], [
            "no control inventory supplied (controls.json); "
            "control_without_ruling skipped — control discovery is not decidable"
        ]
    payload, notes, state = _read_json(path)
    if state:
        if state == ["invalid"]:
            notes.append("controls.json must be a list of {path, symbol?, line?}; ignored")
        return [], notes
    if not isinstance(payload, list):
        notes.append("controls.json must be a list of {path, symbol?, line?}; ignored")
        return [], notes
    entries: List[Dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not item["path"].strip():
            notes.append(f"controls.json entry ignored (needs a 'path'): {item!r}")
            continue
        entry = dict(item)
        entry["path"] = item["path"].strip().replace("\\", "/")
        entries.append(entry)
    return entries, notes
