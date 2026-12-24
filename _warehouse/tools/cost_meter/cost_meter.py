#!/usr/bin/env python3
"""
Genesis Cost Meter
==================
Guardian ruling 2026-08-15/16:

  1. "cap usage for this test at what can be used in one claude session"
  2. "the session is how much usage you are allowed in a 5 hour claude session"
  3. "it would be interesting to be able to understand how much a task is actually costing us
      so at some point we can compare output and price"

Point 2 is the important correction. The budget is **not** the total of one transcript file - it
is the usage allowance inside a **5-hour rolling window**, which spans every session active in
that window. A run that opens six transcripts in four hours spends one allowance, not six.

Ground truth: Claude Code writes a JSONL transcript per session under
``~/.claude/projects/<slug>/<session-id>.jsonl``. Every assistant message carries an ISO
``timestamp`` and a ``usage`` object (input, output, cache_creation, cache_read). Windowing is
therefore exact, not modelled.

Per-task attribution stays exact too: each GAOT-1 WorkUnit runs as its own headless session, so
one transcript maps to one WorkUnit.

Commands
--------
  window    [--hours 5]        Usage in the rolling window ending now. THE operative check.
  check     [--hours 5]        Exit 1 if the window is over budget. For orchestrator polling.
  baseline  [--hours 5]        Derive the window allowance from observed history.
  measure   --session ID       Totals for one session.
  attribute --manifest FILE    Per-WorkUnit cost table for a run.

Weights
-------
COST_UNITS normalises token classes so one number is comparable across tasks; raw totals would
flatter any task that mostly re-read a warm cache. Ratios, not currency.
"""

import argparse
import json
import pathlib
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

PROJECTS_ROOT = pathlib.Path.home() / ".claude" / "projects"

COST_UNITS = {
    "input_tokens": 1.0,
    "cache_creation_input_tokens": 1.25,
    "cache_read_input_tokens": 0.10,
    "output_tokens": 5.0,
}
TOKEN_KEYS = list(COST_UNITS.keys())

WINDOW_HOURS = 5

# ---------------------------------------------------------------------------
# Window allowance. Derived from the largest 5-hour window ever observed across
# all Genesis projects (see `baseline`). Sessions are cut off when the plan
# allowance is exhausted, so the observed maximum is a sound proxy for the
# allowance itself. Refresh with `baseline` whenever the plan changes.
# ---------------------------------------------------------------------------
WINDOW_BUDGET_UNITS = 33_311_814  # largest observed 5h window, ending 2026-08-03 09:56 UTC
                                  # (23,174 usage messages over 69 days of history)

# Fraction of the window GAOT-1 is permitted to consume. Leaves headroom so an
# overrun cannot strand the Guardian without an interactive session to fix it.
GAOT1_SHARE = 0.80


def cost_units(totals):
    return sum(totals.get(k, 0) * COST_UNITS[k] for k in TOKEN_KEYS)


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def iter_usage(since=None, until=None):
    """Yield (timestamp, session_id, project, model, usage_counter) for usage-bearing messages."""
    for path in PROJECTS_ROOT.rglob("*.jsonl"):
        try:
            fh = path.open(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                msg = obj.get("message") or {}
                usage = msg.get("usage")
                if not usage:
                    continue
                ts = parse_ts(obj.get("timestamp"))
                if ts is None:
                    continue
                if since and ts < since:
                    continue
                if until and ts > until:
                    continue
                counter = Counter()
                for key in TOKEN_KEYS:
                    val = usage.get(key)
                    if isinstance(val, int):
                        counter[key] += val
                yield ts, path.stem, path.parent.name, msg.get("model", "unknown"), counter


def fmt_totals(totals, budget=None, label=""):
    lines = []
    if label:
        lines.append(label)
    for key in TOKEN_KEYS:
        lines.append(f"  {key:<30}{totals.get(key, 0):>16,}")
    units = cost_units(totals)
    lines.append(f"  {'COST UNITS':<30}{units:>16,.0f}")
    if budget:
        lines.append(f"  {'% of window allowance':<30}{units / budget * 100:>15.1f}%")
    return "\n".join(lines)


# ---------------------------------------------------------------------------

def cmd_window(args):
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=args.hours)
    totals = Counter()
    sessions = Counter()
    models = Counter()
    for ts, sid, proj, model, counter in iter_usage(since=since):
        totals.update(counter)
        sessions[sid] += 1
        models[model] += 1

    budget = args.budget or WINDOW_BUDGET_UNITS
    print(f"ROLLING {args.hours}h WINDOW  {since:%Y-%m-%d %H:%M} -> {now:%Y-%m-%d %H:%M} UTC")
    print(f"  sessions active in window     {len(sessions):>16}")
    for sid, n in sessions.most_common(8):
        print(f"      {sid[:8]}  {n:>5} messages")
    if models:
        print(f"  models                        {', '.join(sorted(models)):>16}")
    print(fmt_totals(totals, budget))
    print(f"  {'GAOT-1 share (80%)':<30}{budget * GAOT1_SHARE:>16,.0f}")
    return 0


def cmd_check(args):
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=args.hours)
    totals = Counter()
    for _, _, _, _, counter in iter_usage(since=since):
        totals.update(counter)
    units = cost_units(totals)
    budget = (args.budget or WINDOW_BUDGET_UNITS) * (GAOT1_SHARE if args.share else 1.0)
    pct = units / budget * 100 if budget else 0

    if units > budget:
        print(f"BUDGET EXCEEDED  {units:,.0f} / {budget:,.0f} units ({pct:.1f}%) in last {args.hours}h")
        return 1
    if pct >= args.warn:
        print(f"BUDGET WARNING   {units:,.0f} / {budget:,.0f} units ({pct:.1f}%) in last {args.hours}h")
    else:
        print(f"BUDGET OK        {units:,.0f} / {budget:,.0f} units ({pct:.1f}%) in last {args.hours}h")
    return 0


def cmd_baseline(args):
    """Slide a window across all history and report the largest observed usage."""
    events = []
    for ts, sid, _, _, counter in iter_usage():
        events.append((ts, cost_units(counter), counter))
    if not events:
        print("No usage telemetry found.")
        return 1
    events.sort(key=lambda e: e[0])

    width = timedelta(hours=args.hours)
    best_units = 0.0
    best_at = None
    best_totals = Counter()
    left = 0
    running = 0.0
    running_totals = Counter()
    for right, (ts, units, counter) in enumerate(events):
        running += units
        running_totals.update(counter)
        while events[left][0] < ts - width:
            running -= events[left][1]
            running_totals.subtract(events[left][2])
            left += 1
        if running > best_units:
            best_units = running
            best_at = ts
            best_totals = Counter({k: v for k, v in running_totals.items() if v > 0})

    span_days = (events[-1][0] - events[0][0]).days or 1
    print(f"Usage-bearing messages : {len(events):,}")
    print(f"History span           : {events[0][0]:%Y-%m-%d} -> {events[-1][0]:%Y-%m-%d}  ({span_days} days)")
    print()
    print(f"LARGEST OBSERVED {args.hours}h WINDOW  (ending {best_at:%Y-%m-%d %H:%M} UTC)")
    print(fmt_totals(best_totals))
    print()
    print(f"Suggested WINDOW_BUDGET_UNITS = {best_units:,.0f}")
    print(f"GAOT-1 share at {GAOT1_SHARE:.0%}      = {best_units * GAOT1_SHARE:,.0f}")
    return 0


def find_session(session_id):
    for path in PROJECTS_ROOT.rglob("*.jsonl"):
        if path.stem == session_id or path.stem.startswith(session_id):
            return path
    return None


def session_totals(path):
    totals = Counter()
    n = 0
    for _, sid, _, _, counter in iter_usage():
        if sid == path.stem:
            totals.update(counter)
            n += 1
    return totals, n


def cmd_measure(args):
    path = find_session(args.session)
    if not path:
        print(f"Session not found: {args.session}", file=sys.stderr)
        return 2
    totals, n = session_totals(path)
    print(fmt_totals(totals, WINDOW_BUDGET_UNITS,
                     label=f"SESSION {path.stem[:8]}  ({path.parent.name})  {n} messages"))
    return 0


def cmd_attribute(args):
    manifest = json.loads(pathlib.Path(args.manifest).read_text(encoding="utf-8"))
    print(f"RUN {manifest.get('run_id', '?')}\n")
    print(f"{'work unit':<14}{'role':<28}{'outcome':<26}{'cost units':>13}{'% window':>10}")
    print("-" * 91)
    grand = Counter()
    total = 0.0
    for unit in manifest.get("units", []):
        path = find_session(unit["session"]) if unit.get("session") else None
        if not path:
            print(f"{unit['work_unit']:<14}{unit.get('role','?'):<28}"
                  f"{unit.get('outcome','?'):<26}{'no telemetry':>13}{'':>10}")
            continue
        totals, _ = session_totals(path)
        units_ = cost_units(totals)
        total += units_
        grand.update(totals)
        print(f"{unit['work_unit']:<14}{unit.get('role','?'):<28}{unit.get('outcome','?'):<26}"
              f"{units_:>13,.0f}{units_ / WINDOW_BUDGET_UNITS * 100:>9.1f}%")
    print("-" * 91)
    print(f"{'TOTAL':<68}{total:>13,.0f}{total / WINDOW_BUDGET_UNITS * 100:>9.1f}%")
    print()
    print(fmt_totals(grand, WINDOW_BUDGET_UNITS, label="RUN TOTALS"))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Genesis cost meter - rolling-window token telemetry.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, helptext in (("window", "usage in the rolling window ending now"),
                           ("baseline", "derive the window allowance from observed history")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--hours", type=float, default=WINDOW_HOURS)
        p.add_argument("--budget", type=float, default=None)

    c = sub.add_parser("check", help="exit 1 if the window is over budget")
    c.add_argument("--hours", type=float, default=WINDOW_HOURS)
    c.add_argument("--budget", type=float, default=None)
    c.add_argument("--warn", type=float, default=80.0)
    c.add_argument("--share", action="store_true", help="measure against the GAOT-1 80%% share")

    m = sub.add_parser("measure", help="totals for one session")
    m.add_argument("--session", required=True)

    a = sub.add_parser("attribute", help="per-WorkUnit cost table")
    a.add_argument("--manifest", required=True)

    args = ap.parse_args()
    return {"window": cmd_window, "check": cmd_check, "baseline": cmd_baseline,
            "measure": cmd_measure, "attribute": cmd_attribute}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
