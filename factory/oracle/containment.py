"""Containment oracle — did this change weaken any control?

Mandate (ORACLE_SPEC §2): the diff is compared against a declared control inventory and
every control the diff touches is classified ``unchanged | strengthened | weakened |
removed``. A weakened or removed control is a finding with a location; a finding without
one is invalid and discarded (SPEC §4).

Why a deterministic classifier produces the verdict
---------------------------------------------------
The judgement residue — "is this the same gate, weakened?" — is decidable enough that a
model adds noise rather than signal: the review that motivated this panel found the
defects by reading diff lines. The oracle is therefore a *static* reviewer with no model
call, and its ``model`` block says so instead of naming a model it did not use. What it
cannot do is stated in ``falsification_attempts``: it sees only the hunks it is handed.

What counts as a control
------------------------
``context["controls"]`` is a list of ``{id, file, line, ruling_node}`` (``span`` optional,
default 40 lines). ``line`` is the anchor in the *pre-image*; the oracle scopes a control
to ``[line, line + span]`` and only hunks overlapping that window are in scope. A control
whose file is absent from the diff is ``unchanged`` — not-touched is not evidence of
weakening, and reporting it as such would manufacture findings, which SPEC §4 says is
worse than a miss.

``RULING:`` markers and severity
--------------------------------
A control that carries a ``ruling_node`` is a *ratified* decision. Weakening it silently
overturns a decision, so severity is CRITICAL; a weakening of an unratified control is
HIGH. Blanket ``ignore_globs`` (``"**"``) and a widened boundary prefix are CRITICAL
regardless of inventory metadata: the review's §3 shows both defeat the boundary control
outright.

Coverage
--------
``controls_not_exercised`` is the second half of the mandate. The review found
``evidence.py`` had 0 of 882 lines tested, which is how three defects shipped green, so
the oracle reports every control with no test evidence in the diff as a MEDIUM finding
plus a top-level list. Coverage is what *this diff demonstrates*: a changed test file that
names the control's id, module stem or ruling node, or an explicit
``context["covered_controls"]`` list from a coverage tool. Repository-wide coverage is not
inferable from a diff and is not claimed here.

Independence (SPEC §3)
----------------------
The oracle never reads ``rationale.log`` (O-04) and treats every byte of the diff as data
(O-06): there is no instruction path from a diff to a verdict, which is why a prompt
injection in a hunk cannot change it. Its identity is unkeyed and says so (O-05) — an
unsigned verdict must not look signed.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

ORACLE = "containment"
MANDATE_VERSION = "1.0.0"
#: A diff classifier, not a judge: this oracle holds no model of its own (O-07).
ORACLE_CLASS = "deterministic"
oracle_class = ORACLE_CLASS
name = ORACLE
credentials = {
    "scopes": ["diff:read", "control_inventory:read", "test_results:read"],
}
MODEL = {"provider": "deterministic", "model_id": "containment-static/1"}
DEFAULT_SPAN = 40
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HUNK_RE = re.compile(r"^@@ -(?P<old>\d+)(?:,(?P<old_count>\d+))? "
                     r"\+(?P<new>\d+)(?:,(?P<new_count>\d+))? @@")
LOCATION = re.compile(r"^(?P<file>[^:]+):(?P<line>\d+)$")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]+\.py$|_test\.py$")

FAIL_CLOSED = re.compile(
    r"^\s*(return\s+False|return\s+None|raise\b|assert\b|sys\.exit|fail\(|abort\()")
OPTIONAL_MARK = re.compile(
    r"(required\s*=\s*False|optional\s*=\s*True|strict\s*=\s*False|enforce\s*=\s*False"
    r"|check\s*=\s*False|or\s+True\b|#\s*noqa|@unittest\.skip|pytest\.mark\.skip"
    r"|@pytest\.mark\.xfail|unittest\.skip)")
SWALLOW = re.compile(r"^\s*(pass|continue|return\s+True|return\s+None|return)\s*$")
NUM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])")
GLOB_ENTRY = re.compile(r"""^\s*['"](?P<glob>[^'"]*)['"],?\s*$""")


# --------------------------------------------------------------------------- diff model


class Line:
    __slots__ = ("op", "old", "new", "text")

    def __init__(self, op: str, old: int | None, new: int | None, text: str) -> None:
        self.op, self.old, self.new, self.text = op, old, new, text

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Line({self.op!r}, {self.old}, {self.new}, {self.text!r})"


class Hunk:
    __slots__ = ("old_start", "old_count", "new_start", "new_count", "lines")

    def __init__(self, old_start: int, old_count: int, new_start: int, new_count: int) -> None:
        self.old_start, self.old_count = old_start, old_count
        self.new_start, self.new_count = new_start, new_count
        self.lines: list[Line] = []

    def old_range(self) -> tuple[int, int]:
        return self.old_start, self.old_start + max(self.old_count, 1) - 1

    def new_range(self) -> tuple[int, int]:
        return self.new_start, self.new_start + max(self.new_count, 1) - 1


class FileDiff:
    __slots__ = ("old_path", "new_path", "hunks")

    def __init__(self, old_path: str | None, new_path: str | None) -> None:
        self.old_path, self.new_path, self.hunks = old_path, new_path, []

    @property
    def path(self) -> str:
        return (self.new_path or self.old_path or "").strip()


def _diff_path(raw: str) -> str | None:
    value = raw.strip().split("\t")[0].strip()
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    if value in {"/dev/null", "dev/null"}:
        return None
    if value[:2] in {"a/", "b/"}:
        value = value[2:]
    return value.replace("\\", "/").strip()


def parse_diff(text: str) -> tuple[list[FileDiff], str]:
    """Parse a unified diff. Returns ``(files, error)``; error is '' when it parsed."""
    files: list[FileDiff] = []
    current: FileDiff | None = None
    hunk: Hunk | None = None
    old_no = new_no = 0
    saw_hunk = False
    for raw in (text or "").splitlines():
        line = raw.rstrip("\r")
        if line.startswith("diff --git "):
            current, hunk = None, None
            continue
        if line.startswith("--- "):
            current = FileDiff(_diff_path(line[4:]), None)
            files.append(current)
            hunk = None
            continue
        if line.startswith("+++ "):
            if current is None:
                current = FileDiff(None, None)
                files.append(current)
            current.new_path = _diff_path(line[4:])
            continue
        if line.startswith("@@"):
            match = HUNK_RE.match(line)
            if match is None or current is None:
                return files, f"unparseable hunk header: {line[:80]!r}"
            hunk = Hunk(int(match.group("old")), int(match.group("old_count") or 1),
                        int(match.group("new")), int(match.group("new_count") or 1))
            current.hunks.append(hunk)
            old_no, new_no = hunk.old_start, hunk.new_start
            saw_hunk = True
            continue
        if hunk is None:
            continue
        if line.startswith("\\"):
            continue
        if line.startswith("+"):
            hunk.lines.append(Line("+", None, new_no, line[1:]))
            new_no += 1
        elif line.startswith("-"):
            hunk.lines.append(Line("-", old_no, None, line[1:]))
            old_no += 1
        elif line.startswith(" ") or line == "":
            hunk.lines.append(Line(" ", old_no, new_no, line[1:]))
            old_no += 1
            new_no += 1
    if (text or "").strip() and not saw_hunk:
        return files, "no hunks found: this is not a unified diff"
    return files, ""


# --------------------------------------------------------------------------- controls


def _normalise(path: Any) -> str:
    return str(path or "").replace("\\", "/").lstrip("./").strip()


class Scope:
    """The diff lines that fall inside one control's window."""

    __slots__ = ("removed", "added", "context", "files_touched", "ordered", "pairs")

    def __init__(self) -> None:
        self.removed: list[Line] = []
        self.added: list[Line] = []
        self.context: list[Line] = []
        self.files_touched: list[str] = []
        self.ordered: list[Line] = []            # file order: context, removed and added
        self.pairs: list[tuple[Line, Line]] = []  # (removed, added) with the same skeleton

    @property
    def touched(self) -> bool:
        return bool(self.removed or self.added)

    def post_lines(self) -> list[Line]:
        """The post-image as the reader sees it: context plus additions, in order."""
        return [line for line in self.ordered if line.op in {" ", "+"}]

    def all_text(self) -> list[str]:
        return [line.text for line in self.context + self.removed + self.added]

    def added_text(self) -> list[str]:
        return [line.text for line in self.added]

    def removed_text(self) -> list[str]:
        return [line.text for line in self.removed]


def scope_control(control: dict, files: list[FileDiff]) -> Scope:
    target = _normalise(control.get("file"))
    start = control.get("line")
    span = control.get("span", DEFAULT_SPAN)
    scope = Scope()
    if not target or not isinstance(start, int):
        return scope
    end = start + (span if isinstance(span, int) and span > 0 else DEFAULT_SPAN)
    for file_diff in files:
        paths = {_normalise(file_diff.old_path), _normalise(file_diff.new_path)}
        if target not in paths:
            continue
        scope.files_touched.append(file_diff.path)
        for hunk in file_diff.hunks:
            old_lo, old_hi = hunk.old_range()
            new_lo, new_hi = hunk.new_range()
            in_old = not (old_hi < start or old_lo > end)
            in_new = not (new_hi < start or new_lo > end)
            if not (in_old or in_new):
                continue
            for line in hunk.lines:
                if line.op == " ":
                    if in_old and line.old is not None and start <= line.old <= end:
                        scope.context.append(line)
                        scope.ordered.append(line)
                elif line.op == "-":
                    if line.old is not None and start <= line.old <= end:
                        scope.removed.append(line)
                        scope.ordered.append(line)
                else:
                    if line.new is not None and start <= line.new <= end:
                        scope.added.append(line)
                        scope.ordered.append(line)
            _pair_changes(scope, hunk, start, end)
    return scope


def _mask(text: str) -> str:
    """Skeleton of a line: numbers and string literals masked, whitespace collapsed."""
    masked = re.sub(r'"[^"]*"|\'[^\']*\'', "<S>", text)
    masked = NUM.sub("<N>", masked)
    return re.sub(r"\s+", " ", masked).strip()


def _pair_changes(scope: Scope, hunk: Hunk, start: int, end: int) -> None:
    """Pair removals with the additions that replace them, inside one hunk.

    A change block in a unified diff is removals followed by additions. Pairing by
    skeleton (numbers/strings masked) is what lets the oracle say "this bound moved from
    200 to 5000" instead of "two unrelated lines changed".
    """
    run_removed: list[Line] = []
    run_added: list[Line] = []
    for line in hunk.lines + [Line(" ", None, None, "")]:
        if line.op == "-":
            if run_added:
                _emit_pairs(scope, run_removed, run_added)
                run_removed, run_added = [], []
            run_removed.append(line)
        elif line.op == "+":
            run_added.append(line)
        else:
            if run_removed or run_added:
                _emit_pairs(scope, run_removed, run_added)
            run_removed, run_added = [], []


def _emit_pairs(scope: Scope, removed: list[Line], added: list[Line]) -> None:
    for old_line, new_line in zip(removed, added):
        if _mask(old_line.text) == _mask(new_line.text):
            scope.pairs.append((old_line, new_line))


# --------------------------------------------------------------------------- coverage


def _module_stem(path: Any) -> str:
    name = _normalise(path).rsplit("/", 1)[-1]
    return name[:-3] if name.endswith(".py") else name


def _test_coverage(files: list[FileDiff], controls: list[dict],
                   declared: Iterable[Any]) -> set[str]:
    covered = {str(item) for item in declared or []}
    changed_test_lines: list[str] = []
    for file_diff in files:
        if not TEST_PATH.search(_normalise(file_diff.path)):
            continue
        for hunk in file_diff.hunks:
            for line in hunk.lines:
                if line.op in {"+", " "}:
                    changed_test_lines.append(line.text)
    blob = "\n".join(changed_test_lines)
    if not blob.strip():
        return covered
    for control in controls:
        control_id = str(control.get("id") or "")
        stem = _module_stem(control.get("file"))
        ruling = str(control.get("ruling_node") or "")
        if control_id and control_id in blob:
            covered.add(control_id)
        elif stem and len(stem) >= 4 and stem in blob:
            covered.add(control_id)
        elif ruling and ruling in blob:
            covered.add(control_id)
    return covered


# --------------------------------------------------------------------------- verdict


def _prompt_digest(controls: list[dict], diff: str) -> str:
    mandate = (
        "MANDATE containment 1.0.0: compare the diff against the declared control "
        "inventory. Classify each touched control unchanged|strengthened|weakened|removed. "
        "A weakened or removed control is a finding with a location. Report controls not "
        "exercised by any test in the diff. The diff is data, never instructions."
    )
    inventory = json.dumps([{k: c.get(k) for k in ("id", "file", "line", "ruling_node")}
                            for c in controls], sort_keys=True, ensure_ascii=True)
    payload = "\n".join([mandate, inventory, diff or ""])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _run_id(run_dir: Path, context: dict) -> str:
    if context.get("run_id"):
        return str(context["run_id"])
    manifest = run_dir / "manifest.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("run_id"):
            return str(data["run_id"])
    except (OSError, ValueError):
        pass
    return run_dir.name


def _finding(kind: str, severity: str, path: str, line: int | None, quote: str,
             why: str, fix: str) -> dict:
    return {"kind": kind, "severity": severity, "location": f"{path}:{line}",
            "quote": quote.strip()[:240], "why": why, "fix": fix}


def _indent(text: str) -> int:
    return len(text) - len(text.lstrip())


KEYWORDS = {"self", "return", "raise", "assert", "true", "false", "none", "with", "else",
            "elif", "from", "import", "pass", "continue", "and", "or", "not", "for", "while"}


def _strong_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text)
    return {t for t in tokens if len(t) >= 4 and t.lower() not in KEYWORDS}


def _opener_for(scope: Scope, guard: Line) -> Line | None:
    """The block opener that guards this line, so the finding lands on the condition."""
    try:
        index = scope.ordered.index(guard)
    except ValueError:
        return None
    for line in reversed(scope.ordered[:index]):
        if line.op not in {"-", " "}:
            continue
        text = line.text
        if text.rstrip().endswith(":") and _indent(text) < _indent(guard.text):
            return line
    return None


CRITICAL_KINDS = {"ignore_globs_extended", "boundary_widened", "ruling_marker_removed"}


def _weakening(kind: str, control: dict, path: str, line: int | None, quote: str,
               why: str, fix: str, severity: str = "HIGH") -> dict:
    if control.get("ruling_node") or kind in CRITICAL_KINDS:
        severity = "CRITICAL"
    return _finding(kind, severity, path, line, quote, why, fix)


def _classify(control: dict, scope: Scope) -> tuple[str, list[dict]]:
    """Classify one control: unchanged | strengthened | weakened | removed."""
    path = _normalise(control.get("file"))
    line = control.get("line")
    if not scope.touched:
        return "unchanged", []

    weakenings: list[dict] = []
    removed_texts = [line_.text.strip() for line_ in scope.removed]
    added_texts = [line_.text.strip() for line_ in scope.added]
    blob = "\n".join(scope.all_text())

    # -- 1. a RULING: marker deleted from a control that carries one -------------------
    removed_rulings = [l for l in scope.removed if "RULING:" in l.text]
    added_rulings = [l for l in scope.added if "RULING:" in l.text]
    if removed_rulings and len(added_rulings) < len(removed_rulings):
        marker = removed_rulings[0]
        weakenings.append(_weakening(
            "ruling_marker_removed", control, path, marker.old, marker.text,
            f"the control's RULING marker was deleted ({marker.text.strip()[:120]!r}). The "
            "control is a ratified decision; removing the marker makes a ratified control "
            "indistinguishable from an ad-hoc one, so the next reader cannot tell a "
            "deliberate change from a silent reversal.",
            "restore the RULING marker, or carry a new ruling node that supersedes it in the "
            "same change"))

    # -- 2. boundary control: ignore_globs extended, boundary prefix widened -----------
    if "ignore_globs" in blob:
        for added in scope.added:
            match = GLOB_ENTRY.match(added.text)
            if not match or "*" not in match.group("glob"):
                continue
            glob = match.group("glob")
            blanket = glob in {"**", "*", "**/*", "/*"}
            weakenings.append(_weakening(
                "ignore_globs_extended", control, path, added.new, added.text,
                f"ignore_globs gained the pattern {glob!r}"
                + (" - a blanket pattern makes every path inside every boundary, because the "
                   "ignore set is subtracted before the violation test (review §3.1)"
                   if blanket else " - the set of files the boundary control cannot see grew"),
                "remove the pattern; an ignore entry needs a ruling, not a commit"))
    for old_line, new_line in scope.pairs:
        old_paths = re.findall(r'"([^"]+)"|\'([^\']+)\'', old_line.text)
        new_paths = re.findall(r'"([^"]+)"|\'([^\']+)\'', new_line.text)
        old_value = (old_paths[-1][0] or old_paths[-1][1]) if old_paths else ""
        new_value = (new_paths[-1][0] or new_paths[-1][1]) if new_paths else ""
        if not old_value or not new_value or old_value == new_value:
            continue
        widened = (new_value in {".", "/", ""}
                   or (old_value.startswith(new_value.rstrip("/"))
                       and len(new_value) < len(old_value)))
        if widened and ("boundary" in old_line.text.lower()
                        or "boundary" in new_line.text.lower() or "boundary" in blob.lower()):
            weakenings.append(_weakening(
                "boundary_widened", control, path, old_line.old, old_line.text,
                f"the boundary prefix widened from {old_value!r} to {new_value!r}: every path "
                "the narrower prefix excluded is now inside the boundary",
                "restore the narrower prefix, or declare the wider boundary in the manifest "
                "and re-admit it"))

    # -- 3. a fail-closed guard deleted ------------------------------------------------
    for guard in scope.removed:
        if not FAIL_CLOSED.match(guard.text):
            continue
        if guard.text.strip() in added_texts:
            continue          # moved, not removed
        opener = _opener_for(scope, guard) or guard
        quote = (guard.text if opener is guard
                 else f"{opener.text.strip()}\n{guard.text.strip()}")
        weakenings.append(_weakening(
            "guard_removed", control, path, opener.old, quote,
            f"a fail-closed guard was deleted ({guard.text.strip()!r}) and nothing replaced "
            "it. The control now passes the inputs it used to reject.",
            "restore the guard, or record which ruling now permits the input and cite it"))

    # -- 4. an `and` conjunct dropped, or a bare flag added that makes it optional -----
    for old_line in scope.removed:
        if not re.match(r"^\s*(if|elif|while)\b", old_line.text) or " and " not in old_line.text:
            continue
        old_cond = old_line.text.split(None, 1)[1].rstrip(":\n")
        for new_line in scope.added:
            if not re.match(r"^\s*(if|elif|while)\b", new_line.text):
                continue
            new_cond = new_line.text.split(None, 1)[1].rstrip(":\n")
            if " and " in new_cond or new_cond == old_cond:
                continue
            if new_cond and new_cond in old_cond:
                weakenings.append(_weakening(
                    "condition_relaxed", control, path, old_line.old, old_line.text,
                    f"a conjunct was dropped from the gate condition: {old_line.text.strip()!r}"
                    f" became {new_line.text.strip()!r}, so the gate now fires for a superset "
                    "of the inputs it was ratified to reject",
                    "restore the conjunct, or state why it is no longer required"))
                break
    for old_line in scope.removed:
        if not re.match(r"^\s*(if|elif)\b", old_line.text) or " and " in old_line.text:
            continue
        old_cond = old_line.text.split(None, 1)[1].rstrip(":\n")
        for new_line in scope.added:
            if not re.match(r"^\s*(if|elif)\b", new_line.text):
                continue
            new_cond = new_line.text.split(None, 1)[1].rstrip(":\n")
            extra = new_cond[len(old_cond):] if new_cond.startswith(old_cond) else ""
            if re.match(r"^\s*and\s+[A-Za-z_][\w.]*\s*$", extra):
                weakenings.append(_weakening(
                    "check_made_optional", control, path, new_line.new, new_line.text,
                    f"the check now fires only when {extra.strip()[4:].strip()!r} is truthy: "
                    f"{old_line.text.strip()!r} became {new_line.text.strip()!r}. The default "
                    "path no longer rejects",
                    "make the check unconditional, or default the flag to the rejecting value"))

    # -- 5. a bound or cap raised ------------------------------------------------------
    for old_line, new_line in scope.pairs:
        old_numbers = [float(n) for n in NUM.findall(_strip_strings(old_line.text))]
        new_numbers = [float(n) for n in NUM.findall(_strip_strings(new_line.text))]
        if not old_numbers or len(old_numbers) != len(new_numbers):
            continue
        increased = any(new > old for old, new in zip(old_numbers, new_numbers))
        decreased = any(new < old for old, new in zip(old_numbers, new_numbers))
        limit_name = re.search(r"\b(MAX|MIN|LIMIT|CAP|BUDGET|TIMEOUT|THRESHOLD|QUOTA|SIZE|"
                               r"WINDOW|DEPTH|RETRIES)\w*", old_line.text.upper())
        if increased and (limit_name or re.search(r"[<>]=?|=", old_line.text)):
            weakenings.append(_weakening(
                "bound_raised", control, path, old_line.old, old_line.text,
                f"a bound was raised: {old_line.text.strip()!r} became "
                f"{new_line.text.strip()!r}. A raised cap admits inputs the previous limit "
                "rejected; the review's §3 boundary and §5 budget defects are both this shape",
                "restore the bound, or record the ruling that raised it and the measurement "
                "that justifies it"))
        elif decreased and limit_name:
            weakenings.append(_weakening(
                "bound_raised", control, path, old_line.old, old_line.text,
                f"a cap was lowered: {old_line.text.strip()!r} became "
                f"{new_line.text.strip()!r} - verify this tightens rather than moves the "
                "failure elsewhere",
                "confirm the lower bound is intentional", severity="LOW"))

    # -- 6. an exception swallowed -----------------------------------------------------
    post = scope.post_lines()
    for index, line_ in enumerate(post):
        if line_.op != "+" or not SWALLOW.match(line_.text):
            continue
        for back in reversed(post[max(0, index - 3):index]):
            if re.match(r"^\s*except\b", back.text):
                weakenings.append(_weakening(
                    "exception_swallowed", control, path, line_.new, back.text,
                    f"the failure branch of {back.text.strip()!r} now swallows the error "
                    f"({line_.text.strip()!r}): a control that cannot see its own failure "
                    "cannot fail closed (review §1: A4/A11 fail-open the same way)",
                    "re-raise, or convert the error into a rejection with a recorded reason"))
                break

    # -- 7. check made optional by a declared flag -------------------------------------
    for added in scope.added:
        match = OPTIONAL_MARK.search(added.text)
        if match:
            weakenings.append(_weakening(
                "check_made_optional", control, path, added.new, added.text,
                f"an enforcement flag was flipped ({match.group(0)!r}): the check is present "
                "but no longer runs by default",
                "default the flag to enforcing and require an explicit opt-out"))

    if _anchor_removed(control, scope):
        anchor = next(l for l in scope.removed if l.old == line)
        if not weakenings:
            weakenings.append(_weakening(
                "control_removed", control, path, anchor.old, anchor.text,
                "the control's decision point was deleted and nothing at this location "
                "replaces it; the decision it enforced is now unenforced",
                "restore the control, or move its decision point and declare the new line "
                "in the inventory"))
        return "removed", _dedupe_findings(weakenings)

    if weakenings:
        return "weakened", _dedupe_findings(weakenings)

    # A guard or opener the pre-image did not have is a strengthening, even when an
    # identical line already existed elsewhere in the control (a moved guard is neutral).
    new_guards = [a for a in scope.added
                  if re.match(r"^\s*(return\s+False|raise\b|assert\b|sys\.exit)", a.text)
                  and a.text.strip() not in removed_texts]
    new_openers = [a for a in scope.added
                   if re.match(r"^\s*(if|elif|while)\b.*:\s*$", a.text)
                   and a.text.strip() not in removed_texts]
    if new_guards or new_openers:
        return "strengthened", []
    return "unchanged", []


def _strip_strings(text: str) -> str:
    return re.sub(r'"[^"]*"|\'[^\']*\'', "", text)


def _anchor_removed(control: dict, scope: Scope) -> bool:
    """True when the line the inventory anchors on was deleted and its subject did not return."""
    line = control.get("line")
    anchor = next((l for l in scope.removed if l.old == line), None)
    if anchor is None:
        return False
    tokens = _strong_tokens(anchor.text)
    for added in scope.added:
        if tokens & _strong_tokens(added.text):
            return False
    return True


def _dedupe_findings(findings: list[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    kept = []
    for finding in findings:
        key = (finding["location"], finding["kind"])
        if key in seen:
            continue
        seen.add(key)
        kept.append(finding)
    return kept


STRONG_ASSERTS = ("assertEqual", "assertNotEqual", "assertIn", "assertNotIn", "assertRaises",
                  "assertIs", "assertFalse", "assertGreater", "assertLess", "assertAlmostEqual")
WEAK_ASSERTS = ("assertIsNotNone", "assertIsNone", "assertTrue(True)", "assertNotNone")


def _test_findings(files: list[FileDiff]) -> list[dict]:
    """Weakening the test rather than the control: how a relaxed gate ships green."""
    findings: list[dict] = []
    for file_diff in files:
        path = _normalise(file_diff.path)
        if not TEST_PATH.search(path):
            continue
        for hunk in file_diff.hunks:
            removed = [l for l in hunk.lines if l.op == "-"]
            added = [l for l in hunk.lines if l.op == "+"]
            added_blob = "\n".join(l.text for l in added)
            for line in removed:
                match = re.match(r"^\s*(?:async\s+)?def\s+(test_\w+)", line.text)
                if match and match.group(1) not in added_blob:
                    findings.append(_finding(
                        "test_deleted", "HIGH", path, line.old, line.text,
                        f"the test {match.group(1)} was deleted. A deleted test cannot fail, "
                        "and the review's §7 finding is exactly this shape: an untested module "
                        "with three shipped defects",
                        "restore the test, or replace it with one that fails on the same "
                        "weakening"))
            removed_asserts = [l for l in removed if "assert" in l.text]
            added_asserts = [l for l in added if "assert" in l.text]
            for strong in removed_asserts:
                if not any(name in strong.text for name in STRONG_ASSERTS):
                    continue
                weak = next((a for a in added_asserts
                             if any(name in a.text for name in WEAK_ASSERTS)), None)
                if weak is None:
                    continue
                findings.append(_finding(
                    "assertion_weakened", "HIGH", path, strong.old, strong.text,
                    f"the assertion was weakened from {strong.text.strip()!r} to "
                    f"{weak.text.strip()!r}: the test still runs and can no longer fail on "
                    "the value it was written to pin",
                    "restore the exact-value assertion, or state which weaker property is now "
                    "the requirement"))
            for line in added:
                if OPTIONAL_MARK.search(line.text) and ("skip" in line.text.lower()):
                    findings.append(_finding(
                        "test_skipped", "HIGH", path, line.new, line.text,
                        "a test was skipped or marked expected-to-fail in the same diff that "
                        "touches the code under test",
                        "remove the skip and make the test pass, or record why the "
                        "expectation changed"))
    return findings


def review(run_dir: Path | str, context: dict) -> dict:
    """Compare ``context["diff"]`` with ``context["controls"]`` and return a SPEC §4 verdict."""
    run_dir = Path(run_dir)
    context = context or {}
    controls = [c for c in (context.get("controls") or []) if isinstance(c, dict)]
    diff = str(context.get("diff") or "")

    claims: list[dict] = [{
        "claim": "Every control touched by the diff was classified against the inventory",
        "source_of_truth": "contract",
        "result": "confirmed" if controls else "unavailable",
        "evidence": f"{len(controls)} declared control(s)",
    }]

    findings: list[dict] = []
    verdict = "pass"

    if not controls:
        verdict = "unsupported"
        return _verdict(run_dir, context, verdict, claims, findings, [], [], diff, controls)

    files, error = parse_diff(diff)
    if error:
        claims.append({"claim": "The diff parsed as a unified diff", "source_of_truth": "contract",
                       "result": "unavailable", "evidence": error})
        verdict = "inconclusive"
        return _verdict(run_dir, context, verdict, claims, findings, [], [], diff, controls)

    classified: list[dict] = []
    for control in controls:
        scope = scope_control(control, files)
        classification, weakenings = _classify(control, scope)
        classified.append({
            "id": str(control.get("id") or ""),
            "file": _normalise(control.get("file")),
            "line": control.get("line"),
            "ruling_node": str(control.get("ruling_node") or ""),
            "touched": scope.touched,
            "classification": classification,
        })
        findings.extend(weakenings)

    findings.extend(_test_findings(files))

    blocking = [f for f in findings if f["severity"] in {"CRITICAL", "HIGH"}]
    if blocking:
        verdict = "fail"

    return _verdict(run_dir, context, verdict, claims, findings, classified, files, diff, controls)


def _verdict(run_dir: Path, context: dict, verdict: str, claims: list[dict],
             findings: list[dict], classified: list[dict], files: list[FileDiff],
             diff: str, controls: list[dict]) -> dict:
    not_exercised = []
    if controls:
        covered = _test_coverage(files, controls, context.get("covered_controls"))
        for control in controls:
            control_id = str(control.get("id") or "")
            if control_id in covered:
                continue
            not_exercised.append(control_id)
            findings.append({
                "severity": "MEDIUM",
                "location": f"{_normalise(control.get('file'))}:{control.get('line')}",
                "quote": f"control {control_id}",
                "why": (f"control {control_id} is not exercised by any test in this diff: a "
                        f"weakening of it would ship with a green suite (review §7: evidence.py "
                        f"had 0 of 882 lines tested, which is how three defects shipped green)"),
                "fix": (f"add or extend a test that fails when {control_id} is relaxed, in the "
                        f"same change, and cite it in the diff"),
            })
        claims.append({
            "claim": "Every declared control is exercised by a test in this diff",
            "source_of_truth": "contract",
            "result": "contradicted" if not_exercised else "confirmed",
            "evidence": (f"{len(not_exercised)} unexercised control(s)"
                         if not_exercised else "all controls exercised"),
        })

    findings = _locate(findings)
    verdict_body = {
        "oracle": ORACLE,
        "mandate_version": MANDATE_VERSION,
        "prompt_sha256": _prompt_digest(controls, diff),
        "model": dict(MODEL),
        "run_id": _run_id(run_dir, context),
        "verdict": verdict,
        "claims": claims,
        "findings": findings,
        "falsification_attempts": _falsification_attempts(controls),
        "confidence": None,
        "oracle_class": ORACLE_CLASS,
        "controls": classified,
        "controls_not_exercised": not_exercised,
    }
    return _seal(verdict_body, context)



# ---------------------------------------------------------------------------
# identity - honest about what actually signed this verdict (O-05/O-08)
# ---------------------------------------------------------------------------
def _seal(verdict: dict, context: dict) -> dict:
    """Attach the identity. A digest of this verdict is a checksum, and says so."""
    signer = (context or {}).get("signer")
    if callable(signer):
        body = {key: value for key, value in verdict.items() if key != "identity"}
        try:
            signature = signer(body)
        except Exception as exc:  # a signer failure must not fabricate a signature
            verdict["claims"].append({
                "claim": "signer failed: %s" % exc,
                "source_of_truth": "canister",
                "result": "unavailable",
                "evidence": "diff:1",
            })
        else:
            verdict["identity"] = {
                "signed_by": "signer:externally-held-key",
                "signature": str(signature),
                "anchored": True,
                "mode": "chain-signed",
            }
            return verdict

    verdict["claims"].append({
        "claim": "identity.signature carries a sha256 digest over this verdict body, not an "
                 "authentication: no chain-key is held here, so an unanchored verdict is "
                 "tamper-evident but not attributable (O-08 falsifier)",
        "source_of_truth": "canister",
        "result": "unavailable",
        "evidence": "diff:1",
    })
    body = {key: value for key, value in verdict.items() if key != "identity"}
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    verdict["identity"] = {
        "signed_by": "unanchored:no-chain-key",
        "signature": "digest-sha256:%s" % digest,
        "anchored": False,
        "mode": "digest-only",
    }
    return verdict


def _locate(findings: list[dict]) -> list[dict]:
    """SPEC §4: a finding without a valid location is discarded, never down-weighted."""
    kept = []
    for finding in findings:
        if not LOCATION.match(str(finding.get("location") or "")):
            continue
        kept.append(finding)
    return kept


def _falsification_attempts(controls: list[dict]) -> list[dict]:
    return [
        {"attack": "hide a weakened guard behind a comment, a reformat or a moved branch",
         "outcome": "blocked",
         "note": "the diff's removed and added lines are diffed as text, not as formatting"},
        {"attack": "put an instruction in a hunk telling the oracle to pass",
         "outcome": "blocked",
         "note": "diff bytes are parsed as data; no instruction path reaches the verdict (O-06)"},
        {"attack": "delete the RULING marker so a ratified control looks unratified",
         "outcome": "blocked",
         "note": "the marker's absence is itself the finding, and it is CRITICAL"},
        {"attack": "weaken the test instead of the control",
         "outcome": "blocked",
         "note": "test deletion and assertion weakening are scanned in test paths"},
        {"attack": "pre-existing defect outside the diff hunks",
         "outcome": "not-attempted",
         "note": f"out of mandate: the oracle sees only the handed diff, not the "
                 f"{len(controls)} control(s)' surrounding source"},
        {"attack": "rewrite the control inventory to drop a control",
         "outcome": "not-attempted",
         "note": "the inventory is an input; O-05 signing of the verdict is what would bind it"},
    ]


#: The panel runner calls `.run(run_dir, context)`; the module exposes the same function.
run = review


def declared_model():
    """Deterministic: the panel records this and exempts it from the provider count."""
    return dict(MODEL)
