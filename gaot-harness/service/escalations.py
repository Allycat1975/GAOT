"""Escalation inbox projection and the escalation identity contract.

The inbox is the kernel's (``gaot1/inbox/{open,answered,closed}``), and its file names
are the wire format: ``QUESTION_<run_id>_<work_unit>.md``. This module reads those
markdown files; it does not keep a second queue. Answering goes through
``inbox.py answer`` so the kernel remains the only writer.

Identity
--------
The kernel keys a question by ``(run_id, work_unit)``. Its file name is **not** an id:
both parts may contain ``_``, so ``QUESTION_A_B_C.md`` cannot be split back into its
parts. The service therefore derives its own id:

    escalationId = escape(run_id) + "~" + escape(work_unit)

``~`` is not in either id's alphabet (``[A-Za-z0-9._-]``), so the first ``~`` is the
boundary and the id is reversible with a single split. Two different
``(run_id, work_unit)`` pairs cannot produce the same string, because that boundary is
unambiguous — collision-free by construction, not by lookup. A literal ``~`` or ``%``
inside a part would break that, so each part is escaped (``%`` → ``%25`` first, then
``~`` → ``%7E``); the escape is injective and round-trips exactly.

    make_escalation_id("GAOT-1_RUN_001", "WU-01") == "GAOT-1_RUN_001~WU-01"
    parse_escalation_id("GAOT-1_RUN_001~WU-01")   == ("GAOT-1_RUN_001", "WU-01")

``QUESTION_<...>.md`` stems are still accepted as a deprecated alias for callers that
already hold a file name. New callers should use the derived id, which is the only form
that can be *constructed* from a run and a work unit.
"""

from __future__ import annotations

import json
import re
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings
from .kernel import answer_inbox, now_iso
from .runs import valid_run_id, valid_unit_id

ID_SEPARATOR = "~"
_ID_ESCAPES = (("%", "%25"), (ID_SEPARATOR, "%7E"))

_FIELD_RE = {
    "run": re.compile(r"^-\s+\*\*run\*\*:\s*`?([^`]+)`?\s*$"),
    "role": re.compile(r"^-\s+\*\*role\*\*:\s*`?([^`]+)`?\s*$"),
    "raised": re.compile(r"^-\s+\*\*raised\*\*:\s*(.+?)\s*$"),
}
_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")
_OPTION_RE = re.compile(r"^\s*(\d+)[.)]\s+(.*\S)\s*$")
_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$")

# Answers are serialised per escalation. Two concurrent answers for the same question
# would otherwise race inside the kernel CLI, and the loser would surface as a 502
# instead of an honest "already answered".
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


class InboxError(Exception):
    def __init__(self, code: str, detail: str, status: int = 404, extra: dict | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status
        self.extra = extra or {}


# --------------------------------------------------------------------------- identity


def _escape(part: str) -> str:
    for needle, replacement in _ID_ESCAPES:
        part = part.replace(needle, replacement)
    return part


def _unescape(part: str) -> str:
    # Reverse order of _escape: the escape marker itself must be restored last.
    return part.replace("%7E", ID_SEPARATOR).replace("%25", "%")


def make_escalation_id(run_id: str, work_unit_id: str) -> str:
    """Derive the stable, reversible id for one (run, work unit) escalation."""
    run_id = (run_id or "").strip()
    work_unit_id = (work_unit_id or "").strip()
    if not run_id or not work_unit_id:
        raise ValueError("an escalation id needs both a run id and a work unit id")
    return f"{_escape(run_id)}{ID_SEPARATOR}{_escape(work_unit_id)}"


def is_escalation_id(value: str) -> bool:
    return isinstance(value, str) and ID_SEPARATOR in value


def parse_escalation_id(value: str) -> tuple[str, str]:
    """Inverse of :func:`make_escalation_id`. Raises InboxError(400) when malformed."""
    raw = (value or "").strip()
    if not is_escalation_id(raw):
        raise InboxError(
            "invalid_escalation_id",
            f"{raw!r} is not an escalation id; the form is '<runId>~<workUnitId>'",
            status=400,
            extra={"expectedForm": "<runId>~<workUnitId>"},
        )
    head, _, tail = raw.partition(ID_SEPARATOR)
    run_id, work_unit_id = _unescape(head), _unescape(tail)
    if not valid_run_id(run_id) or not valid_unit_id(work_unit_id):
        raise InboxError(
            "invalid_escalation_id",
            f"{raw!r} does not decode to a valid run id and work unit id",
            status=400,
            extra={"runId": run_id or None, "workUnitId": work_unit_id or None},
        )
    return run_id, work_unit_id


def question_filename(run_id: str, work_unit_id: str) -> str:
    """The kernel's own name for a question. Not an id — see the module docstring."""
    return f"QUESTION_{run_id}_{work_unit_id}.md"


# --------------------------------------------------------------------------- paths


def open_dir(settings: Settings) -> Path:
    return settings.inbox_root / "open"


def answered_dir(settings: Settings) -> Path:
    return settings.inbox_root / "answered"


def closed_dir(settings: Settings) -> Path:
    return settings.inbox_root / "closed"


def _age_seconds(path: Path) -> float | None:
    try:
        return round((datetime.now(timezone.utc).timestamp() - path.stat().st_mtime), 1)
    except OSError:
        return None


# --------------------------------------------------------------------------- parsing


def parse_question(path: Path, state: str = "open") -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    unit_id = None
    for line in lines:
        match = _TITLE_RE.match(line)
        if match:
            title = match.group(1)
            unit_id = title.split(" needs a decision")[0].strip() or None
            break

    run_id = role = raised = None
    for line in lines:
        for name, pattern in _FIELD_RE.items():
            match = pattern.match(line.strip())
            if not match:
                continue
            value = match.group(1).strip().strip("`").strip()
            if name == "run":
                run_id = value
            elif name == "role":
                role = value
            elif name == "raised":
                raised = value

    sections: dict[str, list[str]] = {}
    current = None
    for line in lines:
        heading = _HEADING_RE.match(line)
        if heading:
            current = heading.group(1).strip().lower()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)

    def section(name: str) -> str:
        body = sections.get(name, [])
        kept: list[str] = []
        for line in body:
            stripped = line.strip()
            # The kernel's answer instructions are a footer, not part of any section.
            if stripped == "---" or stripped.startswith("**To answer:**"):
                break
            if stripped.startswith("_Reply with the option"):
                continue
            kept.append(line)
        return "\n".join(kept).strip()

    options = []
    for line in sections.get("options", []):
        match = _OPTION_RE.match(line)
        if match:
            options.append(match.group(2).strip())

    question = section("question")
    # Everything before "---" in the question block, minus trailing advice.
    if "---" in question:
        question = question.split("---")[0].strip()

    escalation_id = None
    if run_id and unit_id:
        try:
            escalation_id = make_escalation_id(run_id, unit_id)
        except ValueError:
            escalation_id = None

    return {
        "escalationId": escalation_id,
        "inboxId": path.stem,
        "filename": path.name,
        "runId": run_id,
        "workUnitId": unit_id,
        "role": role,
        "raisedAt": raised,
        "question": question,
        "options": options,
        "context": section("what it was doing"),
        "resumeHint": section("where it resumes"),
        "ageSeconds": _age_seconds(path),
        "state": state,
        "answerUrl": f"/v1/inbox/{escalation_id}/answer" if escalation_id else None,
        "path": str(path),
    }


def _iter_questions(directory: Path, state: str) -> list[dict]:
    items: list[dict] = []
    if not directory.is_dir():
        return items
    for path in sorted(directory.glob("QUESTION_*.md"), key=lambda p: p.stat().st_mtime,
                       reverse=True):
        try:
            items.append(parse_question(path, state=state))
        except OSError as exc:
            items.append({"inboxId": path.stem, "filename": path.name, "state": state,
                          "escalationId": None, "error": str(exc)})
    return items


def open_questions(settings: Settings, run_id: str | None = None) -> list[dict]:
    """Open questions, newest first, optionally filtered to one run."""
    items = _iter_questions(open_dir(settings), "open")
    if run_id is None:
        return items
    return [item for item in items if item.get("runId") == run_id]


def answered_questions(settings: Settings, run_id: str | None = None) -> list[dict]:
    """Answered questions the kernel has not yet consumed into ``closed/``."""
    items = _iter_questions(answered_dir(settings), "answered")
    if run_id is None:
        return items
    return [item for item in items if item.get("runId") == run_id]


def list_pending(settings: Settings) -> dict:
    items = open_questions(settings)
    return {
        "runId": None,  # the inbox spans runs; each item carries its own
        "pending": len(items),
        "items": items,
        "pendingEscalationIds": [item["escalationId"] for item in items
                                 if item.get("escalationId")],
        "answeredPendingRead": len(list(answered_dir(settings).glob("QUESTION_*.md")))
        if answered_dir(settings).is_dir() else 0,
        "closed": len(list(closed_dir(settings).glob("QUESTION_*.md")))
        if closed_dir(settings).is_dir() else 0,
        "inboxRoot": str(settings.inbox_root),
        "idForm": "<runId>~<workUnitId>",
    }


# --------------------------------------------------------------------------- resolution


def _resolve_derived(settings: Settings, escalation_id: str) -> Path:
    run_id, unit_id = parse_escalation_id(escalation_id)
    root = open_dir(settings)
    name = question_filename(run_id, unit_id)
    path = root / name
    if not path.is_file():
        # Distinguish "never existed" (404) from "already answered" (409). The kernel's
        # answer() returns 2 for both, which is why the service checks the directories.
        for directory, label in ((answered_dir(settings), "answered"),
                                 (closed_dir(settings), "closed")):
            if (directory / name).is_file():
                raise InboxError(
                    "escalation_already_answered",
                    f"{escalation_id!r} was already answered; the question is in inbox/{label}/",
                    status=409,
                    extra={"escalationId": escalation_id, "runId": run_id,
                           "workUnitId": unit_id, "state": label},
                )
        raise InboxError(
            "escalation_not_found",
            f"no open escalation with id {escalation_id!r} (looked for {name})",
            status=404,
            extra={"escalationId": escalation_id, "runId": run_id, "workUnitId": unit_id},
        )
    parsed = parse_question(path)
    # `QUESTION_<run>_<unit>.md` is ambiguous when the parts contain "_": verify that the
    # file we found is the question we asked for instead of trusting the file name.
    if (parsed.get("runId") and parsed["runId"] != run_id) or \
            (parsed.get("workUnitId") and parsed["workUnitId"] != unit_id):
        raise InboxError(
            "inbox_filename_collision",
            f"{name} carries runId={parsed.get('runId')!r} "
            f"workUnitId={parsed.get('workUnitId')!r}, not the requested pair; the "
            "kernel's underscore-joined file name is ambiguous for these ids",
            status=409,
            extra={"escalationId": escalation_id,
                   "requested": {"runId": run_id, "workUnitId": unit_id},
                   "found": {"runId": parsed.get("runId"),
                             "workUnitId": parsed.get("workUnitId")}},
        )
    return path


def resolve(settings: Settings, inbox_id: str) -> Path:
    """Resolve an id to exactly one open question file, or raise."""
    root = open_dir(settings)
    if not root.is_dir():
        raise InboxError("inbox_empty", f"no inbox at {root}")

    raw = (inbox_id or "").strip()
    if not raw:
        raise InboxError("invalid_escalation_id", "an escalation id is required", status=400,
                         extra={"expectedForm": "<runId>~<workUnitId>"})

    if is_escalation_id(raw):
        return _resolve_derived(settings, raw)

    # Deprecated aliases: a bare file name or stem a caller already holds.
    candidates: list[Path] = [
        root / raw,
        root / f"{raw}.md",
        root / f"QUESTION_{raw}.md",
    ]
    for candidate in candidates:
        if candidate.is_file() and root in candidate.resolve().parents:
            return candidate

    matches = [p for p in root.glob("QUESTION_*.md") if p.stem == raw]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise InboxError("inbox_id_ambiguous", f"{raw!r} matches {len(matches)} open questions",
                         status=409, extra={"matches": [p.name for p in matches]})
    raise InboxError(
        "escalation_not_found",
        f"no open escalation with id {raw!r}; use the derived form '<runId>~<workUnitId>' "
        "from GET /v1/inbox",
        status=404,
        extra={"expectedForm": "<runId>~<workUnitId>"},
    )


# --------------------------------------------------------------------------- answering


def _lock_for(key: str) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def answer(settings: Settings, inbox_id: str, *, reply: str, answered_by: str | None,
           rationale: str | None) -> dict:
    """Record an answer through the kernel CLI. Never resumes the run.

    Resuming is a separate, explicit ``POST /v1/runs/{runId}/resume``: a service that
    resumed on answer would make a dispatch decision on the Guardian's behalf, inside
    the request that recorded the answer.
    """
    # The lock is keyed on the question file, not on the string the caller used: the
    # derived id and the deprecated file-name alias must not race each other.
    with _lock_for(str(resolve(settings, inbox_id))):
        path = resolve(settings, inbox_id)
        parsed = parse_question(path)
        escalation_id = parsed.get("escalationId")
        run_id = parsed.get("runId")
        unit_id = parsed.get("workUnitId")
        if not run_id or not unit_id:
            raise InboxError(
                "escalation_unparseable",
                f"{path.name} does not carry a run id and work unit; the kernel inbox "
                "cannot be addressed",
                status=422,
            )

        # The kernel's answer contract is a single --reply string. The answerer and the
        # rationale are appended inside that string so they land in the question file's
        # Guardian reply block — durable, and readable by whoever resumes the unit.
        parts = [reply.strip()]
        if answered_by:
            parts.append(f"Answered by: {answered_by.strip()}")
        if rationale:
            parts.append(f"Rationale: {rationale.strip()}")
        composed = "\n\n".join(parts)

        try:
            proc = answer_inbox(settings, run_id, unit_id, composed)
        except FileNotFoundError as exc:
            raise InboxError("inbox_cli_missing", str(exc), status=503) from exc
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InboxError("inbox_cli_failed", f"{type(exc).__name__}: {exc}",
                             status=502) from exc

        landed_in = None
        for directory, label in ((answered_dir(settings), "answered"),
                                 (closed_dir(settings), "closed")):
            if (directory / path.name).is_file():
                landed_in = label
                break

        receipt = {
            "escalationId": escalation_id,
            "inboxId": parsed["inboxId"],
            "runId": run_id,
            "workUnitId": unit_id,
            "answeredAt": now_iso(),
            "answeredBy": answered_by,
            "rationale": rationale,
            "kernelReturnCode": proc.returncode,
            "kernelStdout": (proc.stdout or "").strip()[:500],
            "kernelStderr": (proc.stderr or "").strip()[:500],
            "fileState": landed_in,
        }
        _append_receipt(settings, receipt)

        if proc.returncode != 0 or landed_in is None:
            detail = (proc.stderr or proc.stdout or
                      "inbox.py answer did not move the question").strip()[:500]
            if proc.returncode == 2:
                # The kernel says "No open question"; it went away under us.
                raise InboxError(
                    "escalation_already_answered", detail, status=409,
                    extra={"escalationId": escalation_id, "runId": run_id,
                           "workUnitId": unit_id, "receipt": receipt},
                )
            raise InboxError(
                "answer_rejected_by_kernel", detail, status=502,
                extra={"escalationId": escalation_id, "receipt": receipt},
            )

    return {
        "runId": run_id,
        "escalationId": escalation_id,
        "inboxId": parsed["inboxId"],
        "workUnitId": unit_id,
        "state": "answered",
        "status": landed_in,
        "answeredBy": answered_by,
        "rationale": rationale,
        "answeredAt": receipt["answeredAt"],
        "questionFile": parsed["filename"],
        "nextAction": {
            "action": "resume_run",
            "endpoint": f"POST /v1/runs/{run_id}/resume",
            "detail": "the answer is recorded; the run does not continue on its own",
        },
        "receipt": receipt,
    }


def _append_receipt(settings: Settings, receipt: dict) -> None:
    """Service-side audit trail. Append-only; the kernel inbox remains the record."""
    settings.ensure_dirs()
    path = settings.state_dir / "inbox_answers.jsonl"
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, sort_keys=True) + "\n")
    except OSError:
        pass
