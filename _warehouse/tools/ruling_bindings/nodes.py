"""Read decision nodes from the conversation graph as records.

A node is a markdown file with YAML frontmatter. Only the fields governance
depends on are read — ``name``, ``type``, ``strength``, ``status``, ``date``,
``tags`` — plus one optional field this tool introduces:

    binds:
      - _warehouse/tools/gaot1_durability/durability.py::BoundaryCapture

Each entry is ``path::symbol``; ``path`` alone is allowed when the whole file is
the binding. **Ruling nodes carry no ``binds`` field today** — that is the known
gap — so an absent ``binds`` is *undeclared*, never an error. Reporting absence
is ``check.py``'s job, and only for nodes that look like they bind a control.

The frontmatter reader is deliberately dependency-free: top-level scalars and
lists (flow or block) are supported, which is all this corpus uses.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

DEFAULT_DECISIONS_DIR = Path(
    "_warehouse/knowledge/conversation_graph/decisions"
)

#: Strength at or above which an unbound control is reported.
HIGH_STRENGTH = 9

#: Tags that mark a node as binding a control rather than recording a decision
#: about a name, a price or a filing.
CONTROL_TAGS = frozenset(
    {
        "control",
        "controls",
        "gate",
        "gates",
        "enforcement",
        "fail-closed",
        "rollback",
        "durability",
        "containment",
        "traceability",
        "non-repudiation",
        "root-of-trust",
        "safety",
        "data-integrity",
        "deletion-policy",
        "deny-rules",
        "regression-guard",
        "approval-gate",
        "mainnet-gate",
        "dispatch-control",
        "licence-gate",
        "sandboxing",
        "protected-constant",
        "evidence-state",
        "ledger-write",
        "quarantine",
        "halt-only",
        "overwatch",
    }
)

#: Phrases in the body that indicate the node constrains code.
BODY_INDICATOR_RE = re.compile(
    r"(?i)\b(fail[- ]closed?|enforce[sd]?|enforcement|invariant|"
    r"never automatic(?:ally)?|not enforced|runtime control|control site)\b"
)

_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
_ITEM_RE = re.compile(r"^\s*-\s*(.*)$")


@dataclass(frozen=True)
class Binding:
    """One declared code binding: a path, and optionally a symbol in it."""

    path: str
    symbol: Optional[str] = None
    line: int = 0  # line in the node file where the entry was written
    raw: str = ""

    def __str__(self) -> str:
        return f"{self.path}::{self.symbol}" if self.symbol else self.path


@dataclass(frozen=True)
class DecisionNode:
    name: str
    path: str = ""
    node_type: Optional[str] = None
    strength: Optional[int] = None
    status: Optional[str] = None
    date: Optional[str] = None
    tags: Tuple[str, ...] = ()
    binds: Tuple[Binding, ...] = ()
    frontmatter: Mapping[str, Any] = field(default_factory=dict)
    body: str = ""

    @property
    def declares_binds(self) -> bool:
        return bool(self.binds)

    @property
    def is_high_strength(self) -> bool:
        return self.strength is not None and self.strength >= HIGH_STRENGTH


def control_indicators(node: DecisionNode) -> Tuple[str, ...]:
    """Reasons this node looks like it binds a control. Empty means it does not.

    Heuristic and reported as a *warning* only: which prose decision constrains
    which line of code is not decidable, so this narrows the set rather than
    settling it. A node an auditor knows binds no code is acknowledged in
    ``bindings_exclusions.json`` with a reason.
    """
    reasons: List[str] = []
    for tag in node.tags:
        if tag.lower() in CONTROL_TAGS:
            reasons.append(f"tag:{tag}")
    for match in BODY_INDICATOR_RE.finditer(node.body):
        phrase = match.group(1).lower()
        reason = f"body:{phrase}"
        if reason not in reasons:
            reasons.append(reason)
    return tuple(reasons)


def parse_node_text(
    text: str,
    path: str = "",
    root: str | os.PathLike | None = None,
) -> Optional[DecisionNode]:
    """Parse one node. Returns None if the text is not a named markdown node."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        return None

    meta: Dict[str, Any] = {}
    entries: Dict[str, List[Tuple[int, str]]] = {}
    entry_line: Dict[str, int] = {}

    index = 1
    while index < end:
        match = _KEY_RE.match(lines[index])
        if not match:
            index += 1
            continue
        key, rest = match.group(1), match.group(2)
        entry_line[key] = index + 1
        if rest.strip():
            meta[key] = _parse_value(rest)
            index += 1
            continue
        items: List[Tuple[int, str]] = []
        scan = index + 1
        while scan < end:
            item = _ITEM_RE.match(lines[scan])
            if not item:
                break
            items.append((scan + 1, item.group(1)))
            scan += 1
        if items:
            entries[key] = items
            meta[key] = [_unquote(raw) for _, raw in items]
            index = scan
        else:
            meta[key] = None
            index += 1

    name = meta.get("name")
    if not isinstance(name, str) or not name.strip():
        return None

    return DecisionNode(
        name=name.strip(),
        path=_relative(path, root) if path else "",
        node_type=_as_text(meta.get("type")),
        strength=_as_int(meta.get("strength")),
        status=_as_text(meta.get("status")),
        date=_as_text(meta.get("date")),
        tags=_as_tags(meta.get("tags")),
        binds=_as_binds(meta.get("binds"), entries, entry_line),
        frontmatter=meta,
        body="\n".join(lines[end + 1 :]),
    )


def parse_node_file(
    path: str | os.PathLike, root: str | os.PathLike | None = None
) -> Optional[DecisionNode]:
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_node_text(text, str(path), root)


def load_node_files(
    decisions_dir: str | os.PathLike,
    root: str | os.PathLike | None = None,
) -> List[DecisionNode]:
    """Load every ``*.md`` node directly in `decisions_dir`, in file order.

    Keeps duplicates: the corpus does contain more than one file declaring the
    same ``name``, and a check that silently merged them could not report it.
    """
    directory = Path(decisions_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"not a directory: {directory}")
    found: List[DecisionNode] = []
    for path in sorted(directory.glob("*.md")):
        node = parse_node_file(path, root if root is not None else directory)
        if node is not None:
            found.append(node)
    return found


def load_nodes(
    decisions_dir: str | os.PathLike,
    root: str | os.PathLike | None = None,
) -> Dict[str, DecisionNode]:
    """Load nodes keyed by name. On a duplicate name the last file wins."""
    return {node.name: node for node in load_node_files(decisions_dir, root)}


def resolve_binding(
    repo_root: str | os.PathLike, binding: Binding
) -> Tuple[bool, str]:
    """Check that a declared binding still points at something real."""
    target = Path(repo_root) / binding.path
    if not target.is_file():
        return False, f"bound path does not exist: {binding.path}"
    if binding.symbol is None:
        return True, ""
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # pragma: no cover - unreadable file
        return False, f"bound path is unreadable: {binding.path} ({exc})"
    if _has_symbol(text, binding.symbol, target.suffix.lower()):
        return True, ""
    return False, f"bound symbol no longer exists: {binding.path}::{binding.symbol}"


def default_decisions_dir(repo_root: str | os.PathLike) -> Path:
    return Path(repo_root) / DEFAULT_DECISIONS_DIR


def _has_symbol(text: str, symbol: str, suffix: str) -> bool:
    name = re.escape(symbol)
    if suffix in (".py", ".pyi"):
        if re.search(rf"(?m)^\s*(?:async\s+)?(?:def|class)\s+{name}\b", text):
            return True
        # module-level constant or annotated assignment
        return re.search(rf"(?m)^\s*{name}\s*(?::[^=\n]*)?=", text) is not None
    return re.search(rf"\b{name}\b", text) is not None


def _parse_value(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return None
    if value[:1] in "\"'":
        quote = value[0]
        close = value.find(quote, 1)
        if close != -1:
            return value[1:close]
    value = _strip_comment(value)
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_unquote(part.strip()) for part in inner.split(",") if part.strip()]
    return _unquote(value)


def _strip_comment(value: str) -> str:
    marker = value.find(" #")
    return (value[:marker] if marker != -1 else value).strip()


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _as_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) if value else None
    text = str(value).strip()
    return text or None


def _as_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _as_tags(value: Any) -> Tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, list):
        return tuple(str(v).strip() for v in value if str(v).strip())
    return tuple(part.strip() for part in str(value).split(",") if part.strip())


def _as_binds(
    value: Any,
    entries: Mapping[str, List[Tuple[int, str]]],
    entry_line: Mapping[str, int],
) -> Tuple[Binding, ...]:
    if not value:
        return ()
    if isinstance(value, list) and value and entries.get("binds"):
        pairs = entries["binds"]
    elif isinstance(value, list):
        line = entry_line.get("binds", 0)
        pairs = [(line, str(item)) for item in value]
    else:
        pairs = [(entry_line.get("binds", 0), str(value))]

    binds: List[Binding] = []
    for line, raw in pairs:
        text = _unquote(str(raw)).strip()
        if not text:
            continue
        if text.startswith("{") and text.endswith("}"):
            # tolerant of a mapping written inline: {path: x, symbol: y}
            fields = dict(
                (k.strip(), _unquote(v.strip()))
                for k, _, v in (part.partition(":") for part in text[1:-1].split(",") if ":" in part)
            )
            path = fields.get("path", "")
            symbol = fields.get("symbol") or None
        elif "::" in text:
            path, _, symbol = text.partition("::")
            symbol = symbol.strip() or None
        else:
            path, symbol = text, None
        path = path.strip().replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        if not path:
            continue
        binds.append(Binding(path=path, symbol=symbol, line=line, raw=str(raw)))
    return tuple(binds)


def _relative(path: str, root: str | os.PathLike | None) -> str:
    posix = str(path).replace("\\", "/")
    if root is not None:
        base = Path(root).as_posix().rstrip("/")
        if posix.startswith(base + "/"):
            return posix[len(base) + 1 :]
    return posix
