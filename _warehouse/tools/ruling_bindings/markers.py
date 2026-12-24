"""Find ``RULING: <node-name>`` markers in a source tree.

The marker form is fixed by the Guardian ruling
``rulings-must-be-findable-in-code-2026-10-27``: a ratified ruling that binds a
control carries its node name at the site of the control — in a comment, a
docstring or a constant. This module does not care which of the three it is;
it reads source text and reports every occurrence, with a path and a line.

Deliberately dumb: no parsing of the host language, so a marker is found in
Python, TypeScript, Solidity or a shell script by the same rule. Prose files
(``.md``) are not scanned — the decision nodes themselves quote the marker form
in prose, and a marker in prose is exactly the failure this tool exists to
catch.
"""

from __future__ import annotations

import fnmatch
import os
import re
from concurrent import futures
from dataclasses import dataclass
from types import MappingProxyType
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Tuple

#: The literal prefix. Case-sensitive: ``ruling:`` is not the ratified form.
MARKER_PREFIX = "RULING:"

#: A node name is a kebab-case slug: letters, digits, ``-`` and ``_``.
#: An angle-bracket placeholder (``RULING: <node-name>``) therefore never parses
#: as a marker, which is what keeps the ruling's own prose out of the report.
#: The lookbehind keeps ``CONTROL_WITHOUT_RULING:`` — an identifier that merely
#: ends in the word — from being read as a marker.
_NAME = r"[A-Za-z0-9][A-Za-z0-9_-]*"
MARKER_RE = re.compile(r"(?<![A-Za-z0-9_])" + MARKER_PREFIX + r"[ \t]*(" + _NAME + r")")
_TRAILING = "_-"

#: Source and config extensions. Extend with ``extensions=`` rather than editing.
CODE_EXTENSIONS = frozenset(
    {
        ".py", ".pyi", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx",
        ".sol", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cc", ".cpp",
        ".hpp", ".cs", ".rb", ".php", ".sh", ".bash", ".zsh", ".ps1",
        ".psm1", ".sql", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    }
)

#: Trees that are vendored, generated or archived: not our control sites.
SKIP_DIRS = frozenset(
    {
        ".git", ".hg", ".svn", "__pycache__", "node_modules", "_vendor",
        "_archive", "_worktrees", ".venv", "venv", "env", "dist", "build",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", ".idea", ".vscode",
    }
)

#: Files above this size are not read: a generated blob is not a control site.
MAX_SCAN_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class Marker:
    """One ``RULING:`` occurrence."""

    node: str
    path: str  # repo-relative, posix separators
    line: int  # 1-based
    text: str  # the stripped source line

    def __str__(self) -> str:
        return f"{self.path}:{self.line} -> {self.node}"


@dataclass(frozen=True)
class MarkerScan:
    """Every marker found, in file order, plus the node -> markers map."""

    markers: Tuple[Marker, ...] = ()
    by_node: Mapping[str, Tuple[Marker, ...]] = MappingProxyType({})
    files_scanned: int = 0


def parse_markers(line: str) -> Tuple[str, ...]:
    """Return every node name named by a marker on this line."""
    names = []
    for match in MARKER_RE.finditer(line):
        name = match.group(1).rstrip(_TRAILING)
        if name:
            names.append(name)
    return tuple(names)


def parse_marker(line: str) -> str | None:
    """Return the first node name named on this line, if any."""
    names = parse_markers(line)
    return names[0] if names else None


def scan_file(path: Path, root: Path | None = None) -> Tuple[Marker, ...]:
    """Scan one file. Undecodable bytes are replaced, never fatal."""
    try:
        if path.stat().st_size > MAX_SCAN_BYTES:
            return ()
        raw = path.read_bytes()
    except OSError:
        return ()
    text = raw.decode("utf-8", errors="replace")
    if MARKER_PREFIX not in text:
        return ()
    rel = _relative(path, root)
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        for name in parse_markers(line):
            found.append(Marker(node=name, path=rel, line=number, text=line.strip()))
    return tuple(found)


def scan_tree(
    root: str | os.PathLike,
    *,
    extensions: Iterable[str] | None = None,
    skip_dirs: Iterable[str] | None = None,
    ignore: Iterable[str] | None = None,
    workers: int | None = None,
) -> MarkerScan:
    """Scan a source tree. Raises FileNotFoundError if `root` is not a directory.

    Reads run in a thread pool: on Windows a bare sequential scan of this repo
    takes minutes because per-file read latency dominates, and the cost is I/O,
    not CPU.    Results are collected in walk order, so output is deterministic.

    `ignore` takes fnmatch patterns matched against the repo-relative posix path
    (``"tests/*"``). Use it for fixture files that deliberately contain the
    marker form: a test fixture is not a control site, but a scanner cannot know
    that, and a check that fails on its own fixtures gets switched off.
    """
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"not a directory: {root}")
    exts = {e.lower() for e in (extensions if extensions is not None else CODE_EXTENSIONS)}
    skip = {s.lower() for s in (skip_dirs if skip_dirs is not None else SKIP_DIRS)}

    patterns = tuple(ignore or ())
    paths: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d.lower() not in skip and not d.lower().startswith("_tmp")
        )
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.suffix.lower() not in exts:
                continue
            if patterns and _ignored(_relative(path, root), patterns):
                continue
            paths.append(path)

    if workers is None:
        workers = min(32, (os.cpu_count() or 4) + 4)
    if workers <= 1 or len(paths) < 2:
        per_file = [scan_file(path, root) for path in paths]
    else:
        with futures.ThreadPoolExecutor(max_workers=workers) as pool:
            per_file = list(pool.map(lambda p: scan_file(p, root), paths))

    markers_found = [marker for batch in per_file for marker in batch]

    by_node: Dict[str, list] = {}
    for marker in markers_found:
        by_node.setdefault(marker.node, []).append(marker)
    return MarkerScan(
        markers=tuple(markers_found),
        by_node=MappingProxyType({k: tuple(v) for k, v in by_node.items()}),
        files_scanned=len(paths),
    )


def _ignored(rel: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(rel, pattern) for pattern in patterns)


def _relative(path: Path, root: Path | None) -> str:
    if root is not None:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            pass
    return path.as_posix()
