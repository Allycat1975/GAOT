#!/usr/bin/env python3
"""
GAOT-1 Escalation Inbox  (precondition P5)
==========================================
The channel that turns an unattended batch job into autonomous operation.

Postma's AgentOS invariant, stated twice in the source teardown:
    "whenever they need me and ONLY whenever they need me, they will send me a message"

Genesis had no equivalent. The morning briefing is one-way, file-based, and read at 07:00 - so a
blocked agent at 23:00 was discovered eight hours later, if at all.

Layout
------
    _warehouse/tools/gaot1/inbox/
        open/       QUESTION_<run>_<unit>.md   agent wrote it, then blocked
        answered/   same filename              Guardian's reply; agent resumes
        closed/     archived after resume
        inbox.md    human-readable queue, newest first

Contract
--------
1. A blocked WorkUnit calls ask() with a question and, wherever the answer is selectable,
   explicit options. It then waits.
2. notify() fires a push so the Guardian learns immediately rather than at 07:00.
3. The Guardian answers by writing the file into answered/ (or replying with the option number).
4. wait_for_answer() resumes the unit and records how long the human took.

Multiple choice is preferred deliberately: a question answerable by picking option 2 at 06:00
gets answered; an essay prompt does not.
"""

import argparse
import json
import pathlib
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).parent / "inbox"
OPEN_DIR = ROOT / "open"
ANSWERED_DIR = ROOT / "answered"
CLOSED_DIR = ROOT / "closed"
QUEUE = ROOT / "inbox.md"


def _ensure():
    for d in (OPEN_DIR, ANSWERED_DIR, CLOSED_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def ask(run_id, work_unit, role, question, options=None, context="", resume_hint=""):
    """Write a question and return its path. The caller then blocks."""
    _ensure()
    name = f"QUESTION_{run_id}_{work_unit}.md"
    path = OPEN_DIR / name

    lines = [
        f"# {work_unit} needs a decision",
        "",
        f"- **run**: `{run_id}`",
        f"- **role**: `{role}`",
        f"- **raised**: {_now()}",
        "",
        "## Question",
        "",
        question,
        "",
    ]
    if options:
        lines += ["## Options", ""]
        for i, opt in enumerate(options, 1):
            lines.append(f"{i}. {opt}")
        lines += ["", "_Reply with the option number, or free text if none fit._", ""]
    if context:
        lines += ["## What it was doing", "", context, ""]
    if resume_hint:
        lines += ["## Where it resumes", "", resume_hint, ""]
    lines += [
        "---",
        "**To answer:** write your reply at the bottom of this file and move it to",
        f"`inbox/answered/{name}`, or run:",
        "",
        "```powershell",
        f'python inbox.py answer --run {run_id} --unit {work_unit} --reply "your answer"',
        "```",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    _refresh_queue()
    notify(f"GAOT-1 {work_unit} needs you", question[:180])
    return path


def notify(title, body):
    """Push to the Guardian. Falls back silently to the queue file if unavailable."""
    try:
        ps = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,"
            " ContentType=WindowsRuntime] > $null; "
            "$t=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            f"$t.GetElementsByTagName('text').Item(0).AppendChild($t.CreateTextNode({json.dumps(title)}))>$null; "
            f"$t.GetElementsByTagName('text').Item(1).AppendChild($t.CreateTextNode({json.dumps(body)}))>$null; "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('GAOT-1')"
            ".Show([Windows.UI.Notifications.ToastNotification]::new($t))"
        )
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=20)
    except Exception:
        pass  # the queue file is the durable channel; the push is a convenience


def answer(run_id, work_unit, reply):
    _ensure()
    name = f"QUESTION_{run_id}_{work_unit}.md"
    src = OPEN_DIR / name
    if not src.exists():
        print(f"No open question for {work_unit} in run {run_id}", file=sys.stderr)
        return 2
    body = src.read_text(encoding="utf-8")
    body += f"\n\n---\n\n## Guardian reply ({_now()})\n\n{reply}\n"
    (ANSWERED_DIR / name).write_text(body, encoding="utf-8")
    src.unlink()
    _refresh_queue()
    print(f"Answered {work_unit}.")
    return 0


def wait_for_answer(run_id, work_unit, timeout_s=None, poll_s=15):
    """Block until answered. Returns (reply_text, waited_seconds) or (None, waited) on timeout."""
    name = f"QUESTION_{run_id}_{work_unit}.md"
    target = ANSWERED_DIR / name
    started = time.time()
    while True:
        if target.exists():
            text = target.read_text(encoding="utf-8")
            reply = text.split("## Guardian reply")[-1].strip() if "## Guardian reply" in text else text
            CLOSED_DIR.mkdir(parents=True, exist_ok=True)
            target.rename(CLOSED_DIR / name)
            _refresh_queue()
            return reply, time.time() - started
        if timeout_s is not None and (time.time() - started) > timeout_s:
            return None, time.time() - started
        time.sleep(poll_s)


def _refresh_queue():
    _ensure()
    rows = []
    for path in sorted(OPEN_DIR.glob("QUESTION_*.md"), key=lambda p: p.stat().st_mtime, reverse=True):
        first = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                first = line[2:].strip()
                break
        age_min = (time.time() - path.stat().st_mtime) / 60
        rows.append(f"- **OPEN** [{path.name}](open/{path.name}) - {first} _(waiting {age_min:.0f} min)_")
    body = ["# GAOT-1 Inbox", "", f"_refreshed {_now()}_", ""]
    body += ["## Waiting on you", ""] + (rows or ["_nothing open_"])
    QUEUE.write_text("\n".join(body) + "\n", encoding="utf-8")


def cmd_status(_):
    _ensure()
    _refresh_queue()
    open_qs = list(OPEN_DIR.glob("QUESTION_*.md"))
    print(f"open questions   : {len(open_qs)}")
    for p in open_qs:
        print(f"   {p.name}  waiting {(time.time() - p.stat().st_mtime) / 60:.0f} min")
    print(f"answered (unread): {len(list(ANSWERED_DIR.glob('QUESTION_*.md')))}")
    print(f"closed           : {len(list(CLOSED_DIR.glob('QUESTION_*.md')))}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="GAOT-1 escalation inbox")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("ask")
    a.add_argument("--run", required=True)
    a.add_argument("--unit", required=True)
    a.add_argument("--role", default="unknown")
    a.add_argument("--question", required=True)
    a.add_argument("--option", action="append", default=[])

    n = sub.add_parser("answer")
    n.add_argument("--run", required=True)
    n.add_argument("--unit", required=True)
    n.add_argument("--reply", required=True)

    sub.add_parser("status")

    args = ap.parse_args()
    if args.cmd == "ask":
        p = ask(args.run, args.unit, args.role, args.question, args.option or None)
        print(f"Raised: {p}")
        return 0
    if args.cmd == "answer":
        return answer(args.run, args.unit, args.reply)
    return cmd_status(args)


if __name__ == "__main__":
    sys.exit(main())
