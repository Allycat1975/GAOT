"""Fixtures for the escalation state-machine tests.

The kernel cannot raise a real escalation in a test: ``runner.py`` only enters its
escalation branch on a real dispatch (``not --dry-run``), which would spend budget and
call a live worker. So these tests run against a **test double of the kernel's
escalation contract**, built in a throwaway kernel directory:

* the real ``inbox.py`` is copied in and used unchanged (its paths resolve from
  ``Path(__file__).parent``), so the wire format and the CLI are the kernel's own;
* ``runner.py`` is a stub that mirrors only what this service depends on — a properly
  hash-chained ledger, a question raised through ``inbox.ask``, and a
  ``wait_for_answer`` call bounded by ``--escalation-wait``, exactly as runner.py does.

The stub **refuses** to accept an ``--escalation-wait`` above ``STUB_HARD_CEILING``. A
regression that handed the kernel its 1800 s default therefore fails the suite in
seconds instead of hanging it, and no test ever sleeps for the kernel's escalation wait.

Two shapes are modelled, because they are different states:

``park``  the unit parks and the run still records ``run/end`` — what runner.py does
          after ``escalated_unanswered``. The run is then closed, and the kernel refuses
          to resume it (``ResumeIndex.verify_resumable``).
``open``  the unit parks and the process dies without ``run/end`` — a run killed while
          parked, and the only shape in which a resume is accepted.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from service.config import DEFAULT_KERNEL_DIR, Settings

TOKEN = "f2-escalation-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
IDEMPOTENCY = {"Idempotency-Key": "f2-escalation-test"}

WORK_UNIT = "WU-F2-ESC"
CONFIRMED_ID = "MYC-F2-0001"
QUESTION = "Should the findings include the credentials inventory?"

# The kernel's escalation wait, as runner.py documents it. No test may approach it.
KERNEL_DEFAULT_ESCALATION_WAIT = 1800
STUB_HARD_CEILING = 120

UNIT = {
    "work_unit": WORK_UNIT,
    "role": "security_auditor",
    "avatar": "security_auditor",
    "expected_owner": "ceo_genesis_holdings",
    "boundary": "docs",
    "rationale": "F2 proof: an escalation is a state, not a held request.",
    "task": "Summarise the security review and stop for the credentials question.",
    "definition_of_done": ["the question is in the inbox"],
    "worker": "hermes_rlm",
    "output_file": "docs/F2_ESCALATION_PROOF.md",
    "escalation_options": ["Include it", "Exclude it"],
}


STUB_RUNNER = '''#!/usr/bin/env python3
"""Test double for the GAOT-1 kernel's escalation contract. NOT the kernel.

Mirrors the parts of _warehouse/tools/gaot1/runner.py this service depends on:
`--manifest`, `--run-id`, `--resume`, `--escalation-wait`, a hash-chained ledger, and
the ask-then-wait escalation sequence. Everything else is absent on purpose.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import inbox  # noqa: E402

CEILING = __CEILING__


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


class Ledger:
    def __init__(self, path):
        self.path = path
        self.entries = []
        if path.is_file():
            self.entries = [json.loads(line) for line in
                            path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def append(self, kind, payload):
        seq = len(self.entries) + 1
        ts = now()
        prev = self.entries[-1]["entry_hash"] if self.entries else "0" * 64
        body = canonical({"seq": seq, "ts_utc": ts, "kind": kind, "payload": payload})
        entry = {"seq": seq, "ts_utc": ts, "kind": kind, "payload": payload,
                 "prev_hash": prev,
                 "entry_hash": hashlib.sha256((prev + body).encode("utf-8")).hexdigest()}
        self.entries.append(entry)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--unit-timeout", type=int, default=1500)
    parser.add_argument("--run-timeout", type=int, default=36000)
    parser.add_argument("--escalation-wait", type=int, default=1800)
    args = parser.parse_args()

    if args.escalation_wait > CEILING:
        # Fail fast instead of blocking a suite for the kernel's 1800 s default.
        print(f"STUB REFUSED: --escalation-wait {args.escalation_wait} > {CEILING}; the "
              "service must never hand the kernel its in-process blocking default",
              file=sys.stderr)
        return 3

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    unit = manifest["units"][0]
    work_unit = unit["work_unit"]
    role = unit.get("role", "unknown")
    mode = unit.get("x_stub_mode") or manifest.get("x_stub_mode") or "park"

    run_dir = HERE / "runs" / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "stub_argv.json").write_text(json.dumps({
        "argv": sys.argv[1:], "escalationWait": args.escalation_wait,
        "resume": args.resume, "mode": mode}, indent=2), encoding="utf-8")

    ledger = Ledger(run_dir / "ledger.jsonl")
    if not any(entry["kind"] == "run/start" for entry in ledger.entries):
        ledger.append("run/start", {"manifest_fingerprint": fingerprint(manifest),
                                    "started_at": now()})

    if args.dry_run:
        # runner.py's escalation branch requires `not --dry-run`; a dry run wires the
        # unit and exits 1 (verify_manifest requires dry_run=false).
        ledger.append("unit/start", {"unit_id": work_unit})
        ledger.append("unit/outcome", {"unit_id": work_unit, "outcome": "dry_run_wiring",
                                       "details": {"escalation_status": "none"}})
        ledger.append("run/end", {"ended_at": now()})
        print("STUB: dry run wired, nothing dispatched")
        return 1

    inbox.notify = lambda *a, **k: None   # the queue file is the durable channel

    resolved = False
    reply = None
    if args.resume:
        # A re-dispatched unit re-escalates, and the recorded answer resolves it. This
        # collapses ask+wait into one step; it deliberately does not reproduce the
        # kernel's orphaned open-file behaviour.
        reply, _waited = inbox.wait_for_answer(args.run_id, work_unit, timeout_s=0)
        resolved = reply is not None

    ledger.append("unit/start", {"unit_id": work_unit})

    if not resolved:
        inbox.ask(args.run_id, work_unit, role, __QUESTION__,
                  options=unit.get("escalation_options"), context=unit.get("task", "")[:200],
                  resume_hint=f"Resume {work_unit} in {unit.get('boundary')}")
        reply, waited = inbox.wait_for_answer(args.run_id, work_unit,
                                              timeout_s=args.escalation_wait)
        resolved = reply is not None

    ledger.append("unit/outcome", {
        "unit_id": work_unit,
        "outcome": "escalated_and_resolved" if resolved else "escalated_unanswered",
        "details": {"role": role,
                    "escalation_status": "resolved" if resolved else "unanswered",
                    "guardian_reply": (reply or "")[:500]},
    })

    if mode == "open" and not resolved:
        # Killed while parked: no run/end, so the kernel would still accept a resume.
        print("STUB: parked without run/end (mode=open)")
        return 0

    ledger.append("run/end", {"ended_at": now()})
    (run_dir / "manifest.json").write_text(json.dumps({
        "run_id": args.run_id, "dry_run": args.dry_run, "started": now(), "finished": now(),
        "units": [{"work_unit": work_unit, "role": role,
                   "outcome": "escalated_and_resolved" if resolved else "escalated_unanswered"}],
    }, indent=2), encoding="utf-8")
    print(f"STUB: {'resolved' if resolved else 'parked'} {work_unit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def stub_kernel(tmp: Path) -> Path:
    """Build a throwaway kernel dir: the real inbox CLI plus the stub runner."""
    root = tmp / "stub-kernel"
    for sub in ("open", "answered", "closed"):
        (root / "inbox" / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy2(DEFAULT_KERNEL_DIR / "inbox.py", root / "inbox.py")
    (root / "runs").mkdir(parents=True, exist_ok=True)
    source = (STUB_RUNNER
              .replace("__CEILING__", str(STUB_HARD_CEILING))
              .replace("__QUESTION__", json.dumps(QUESTION)))
    (root / "runner.py").write_text(source, encoding="utf-8")
    return root


def settings_for(tmp: Path, *, stub_mode: str = "park", **overrides) -> Settings:
    values = {
        "token": TOKEN,
        "kernel_dir": stub_kernel(tmp),
        "state_dir": tmp / "state",
        "manifest_root": tmp,
        "python": sys.executable,
        "confirmed_workunits_path": confirmed_registry(tmp, stub_mode),
        "escalation_wait_s": 0,
        "max_escalation_wait_s": 60,
        "await_state_s": 10.0,
        "max_await_state_s": 60.0,
    }
    values.update(overrides)
    return Settings(**values)


def confirmed_registry(tmp: Path, stub_mode: str = "park") -> Path:
    """A confirmed WorkUnit whose manifest entry tells the stub which shape to play."""
    unit = dict(UNIT)
    unit["x_stub_mode"] = stub_mode
    path = tmp / "confirmed_workunits.json"
    path.write_text(json.dumps({"workUnits": [
        {"id": CONFIRMED_ID, "confirmed": True, "manifest_unit": unit}
    ]}, indent=2), encoding="utf-8")
    return path


def stub_argv(settings: Settings, run_id: str) -> dict:
    path = settings.kernel_dir / "runs" / run_id / "stub_argv.json"
    return json.loads(path.read_text(encoding="utf-8"))


def stub_questions(settings: Settings, state: str = "open") -> list[Path]:
    directory = settings.kernel_dir / "inbox" / state
    return sorted(directory.glob("QUESTION_*.md"))


def ledger_kinds(settings: Settings, run_id: str) -> list[str]:
    path = settings.kernel_dir / "runs" / run_id / "ledger.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line)["kind"] for line in
            path.read_text(encoding="utf-8").splitlines() if line.strip()]
