"""Subprocess adapter for the GAOT-1 kernel.

Rules this module keeps, because the PRD's first risk is "the service wrapper may
change timing":

* ``runner.py`` / ``inbox.py`` are executed, never imported.
* No flag is added that the kernel's CLI does not document.
* No run artefact is written by this process: ``runs/<run_id>/`` fills up from the
  kernel's own writes and the service keeps its bookkeeping under ``state_dir``.
  The one exception is the run *directory* itself — ``claim_run_dir`` creates it
  with ``exist_ok=False`` before dispatch. That mkdir is the claim: it is the only
  atomic way to know that nobody else owns ``runs/<run_id>``, and the kernel's own
  ``mkdir(parents=True, exist_ok=True)`` then writes into the directory we claimed.
  Nothing else inside it is ever touched from here.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .config import Settings

_JOBS: dict[str, dict] = {}
_JOBS_LOCK = threading.Lock()

# A generated id plus a "-a1b2" suffix must still satisfy runs.valid_run_id.
MAX_RUN_ID_LEN = 120
MAX_CLAIM_ATTEMPTS = 8

# The service's own configuration namespace. None of it is the kernel's business:
# GAOT_HARNESS_TOKEN is the service's bearer token, and the rest of GAOT_* is how this
# process was told to find its paths. A child that inherited them could read the token
# out of its own environment — the runner, the audit tool and the cost meter all can.
_SERVICE_ENV_PREFIX = "GAOT_"
# Belt and braces: anything credential-shaped is dropped whatever it is called, so a
# token exported under another name still does not reach the child.
_SECRET_ENV_RE = re.compile(
    r"(?i)(token|secret|passw|api[_-]?key|credential|authorization|bearer|private[_-]?key)"
)


class RunDirUnavailable(RuntimeError):
    """``runs/<run_id>`` already exists and this caller may not reuse it."""

    def __init__(self, run_id: str, path: Path):
        super().__init__(f"run directory already exists: {path}")
        self.run_id = run_id
        self.path = path



def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Explicitly passed to the kernel child: the service's own GAOT_* variables stay here,
# but the ledger key path (outside the run directory) must reach the kernel so it writes
# and verifies keyed chains. The legacy opt-in is for explicit test/migration runs only.
_CHILD_ENV_PASSTHROUGH = frozenset({"GAOT_LEDGER_KEY_PATH", "GAOT_LEDGER_LEGACY_OK"})


def child_env(base: dict | None = None) -> dict:
    """The environment a kernel child is given: what it needs, not what we know.

    ``os.environ`` minus every ``GAOT_*`` variable (this service's own configuration,
    including its bearer token) minus anything credential-shaped. What survives —
    ``PATH``, ``SystemRoot``, ``TEMP``, locale, ``PYTHON*``, ``HERMES_*`` — is what the
    kernel actually reads. ``OLLAMA_API_KEY`` is dropped on purpose: the kernel's
    ``ollama_credential`` falls back to the Windows Credential Manager, so inheriting an
    env key would hand the child a wider credential than it needs.

    A child process can read its environment; that is the whole problem with copying
    ours. This is the one place the environment is built for ``Popen`` and ``probe``.
    """
    source = os.environ if base is None else base
    env: dict[str, str] = {}
    for key, value in source.items():
        upper = key.upper()
        if _SECRET_ENV_RE.search(key):
            continue
        if upper.startswith(_SERVICE_ENV_PREFIX) and upper not in _CHILD_ENV_PASSTHROUGH:
            continue
        env[key] = value
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    return env


# Backwards-compatible alias: the previous private name, kept so nothing that imported
# it silently starts copying the token again.
_child_env = child_env


def probe(args: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess:
    """Run a short, read-only kernel probe (licence audit, cost meter, inbox CLI)."""
    return subprocess.run(
        args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=child_env(),
    )


# --------------------------------------------------------------------------- health probes


def licence_snapshot(settings: Settings) -> dict:
    """FULL-of-total asset records, computed exactly as runner.load_licences does.

    One asset_id can appear twice (avatar + role) and the counts are per-record, not
    per-id — runner logs "71 FULL of 86 asset records (43 asset ids)". Reimplementing
    this differently would make health disagree with the kernel.
    """
    tool = settings.audit_tool
    if not tool.is_file():
        return {"full": None, "total": None, "ok": False, "error": "role_harness_audit.py not found"}
    try:
        proc = probe([settings.python, str(tool), "--json"], settings.repo_root,
                     settings.probe_timeout_s)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"full": None, "total": None, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        return {
            "full": None,
            "total": None,
            "ok": False,
            "error": "unparseable audit output",
            "stdout": (proc.stdout or "")[:400],
            "stderr": (proc.stderr or "")[:400],
        }
    records = [(a.get("asset_type", "?"), a.get("licence_state")) for a in data.get("assets", [])]
    return {
        "full": sum(1 for _t, state in records if state == "FULL"),
        "total": len(records),
        "assetIds": len(data.get("assets", [])),
        "ok": proc.returncode == 0,
        "states": data.get("licence_state_counts", {}),
    }


_BUDGET_RE = re.compile(r"([\d,]+)\s*/\s*([\d,]+)\s*units")


def budget_snapshot(settings: Settings) -> dict:
    """`cost_meter.py check --hours 5 --share` — the same pre-dispatch call the kernel makes."""
    meter = settings.cost_meter
    if not meter.is_file():
        return {"used": None, "window": None, "ok": False, "error": "cost_meter.py not found"}
    try:
        proc = probe([settings.python, str(meter), "check", "--hours", "5", "--share"],
                     settings.repo_root, settings.probe_timeout_s)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"used": None, "window": None, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    line = output.splitlines()[-1] if output else ""
    match = _BUDGET_RE.search(line)
    used = int(match.group(1).replace(",", "")) if match else None
    window = int(match.group(2).replace(",", "")) if match else None
    return {
        "used": used,
        "window": window,
        "ok": proc.returncode == 0,
        "returnCode": proc.returncode,
        "unit": "cost units",
        "windowHours": 5,
        "label": line or None,
    }


def last_run_at(settings: Settings) -> str | None:
    """Most recent run/start timestamp across run directories."""
    latest: tuple[float, str] | None = None
    runs_dir = settings.runs_dir
    if not runs_dir.is_dir():
        return None
    for run_dir in runs_dir.iterdir():
        ledger_path = run_dir / "ledger.jsonl"
        if not run_dir.is_dir() or not ledger_path.is_file():
            continue
        try:
            with ledger_path.open("r", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    if '"run/start"' not in line:
                        continue
                    payload = json.loads(line).get("payload", {})
                    started = payload.get("started_at")
                    if not started:
                        continue
                    stamp = datetime.fromisoformat(started).timestamp()
                    if latest is None or stamp > latest[0]:
                        latest = (stamp, started)
                    break
        except (OSError, ValueError):
            continue
    return latest[1] if latest else None


# --------------------------------------------------------------------------- run dispatch


def build_args(settings: Settings, manifest_path: Path, run_id: str, *, dry_run: bool,
               resume: bool = False, unit_timeout: int | None = None,
               run_timeout: int | None = None, escalation_wait: int | None = None) -> list[str]:
    args = [
        settings.python,
        str(settings.runner_path),
        "--manifest", str(manifest_path),
        "--run-id", run_id,
    ]
    if dry_run:
        args.append("--dry-run")
    if resume:
        args.append("--resume")
    if unit_timeout is not None:
        args += ["--unit-timeout", str(int(unit_timeout))]
    if run_timeout is not None:
        args += ["--run-timeout", str(int(run_timeout))]
    # Always explicit. Leaving the flag off hands the kernel its own 1800 s default,
    # which is the in-process block on an answer only this service can serve — the
    # self-deadlock PRD §5 rule 5 removes. Default 0 parks the unit at once.
    if escalation_wait is None:
        escalation_wait = settings.escalation_wait_s
    args += ["--escalation-wait", str(int(escalation_wait))]
    return args


def job_path(settings: Settings, run_id: str) -> Path:
    return settings.jobs_dir / run_id / "job.json"


def manifest_copy_path(settings: Settings, run_id: str) -> Path:
    return settings.jobs_dir / run_id / "input_manifest.json"


def log_path(settings: Settings, run_id: str) -> Path:
    return settings.logs_dir / f"{run_id}.log"


def claim_run_dir(settings: Settings, run_id: str, *, suffix_on_collision: bool,
                  max_attempts: int = MAX_CLAIM_ATTEMPTS) -> tuple[str, Path]:
    """Claim ``runs/<run_id>`` before dispatch and return the id actually claimed.

    The claim is ``mkdir(exist_ok=False)``: the filesystem decides, once, which
    caller owns the id. The kernel's own ``mkdir(exist_ok=True)`` then finds the
    directory already present and writes into it, so the kernel is never handed a
    directory another run owns.

    ``suffix_on_collision`` distinguishes the two callers. A **generated** id that
    happens to exist (a clock with second granularity, two starts in one second, a
    previous process that used the same stamp) is retried with a short random
    suffix — the caller never asked for that exact id, so silently reusing another
    run's directory would be the bug this exists to prevent. A **caller-supplied**
    id that exists is refused, because reusing it is exactly what was asked for and
    it is not this service's id to hand out twice.
    """
    from .runs import valid_run_id  # deferred: runs imports kernel at module load

    settings.runs_dir.mkdir(parents=True, exist_ok=True)
    candidate = run_id
    path = settings.runs_dir / candidate
    for attempt in range(1, max_attempts + 1):
        if attempt > 1:
            suffix = secrets.token_hex(2)
            candidate = f"{run_id}-{suffix}"
            if len(candidate) > MAX_RUN_ID_LEN:
                candidate = f"{run_id[:MAX_RUN_ID_LEN - len(suffix) - 1]}-{suffix}"
            path = settings.runs_dir / candidate
        if not valid_run_id(candidate):
            raise RunDirUnavailable(candidate, path)
        try:
            path.mkdir(exist_ok=False)
        except FileExistsError:
            if not suffix_on_collision:
                raise RunDirUnavailable(candidate, path) from None
            continue
        return candidate, path
    raise RunDirUnavailable(candidate, path)


def discard_run_dir(path: Path) -> bool:
    """Remove a claimed directory that never received a dispatch (only when empty)."""
    try:
        path.rmdir()
        return True
    except OSError:
        return False


def write_job(settings: Settings, job: dict) -> None:
    path = job_path(settings, job["runId"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, indent=2, sort_keys=True), encoding="utf-8")


def read_job(settings: Settings, run_id: str) -> dict | None:
    path = job_path(settings, run_id)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def process_alive(pid: int | None) -> bool:
    """Is the recorded child pid still running? Unknown counts as dead, never live."""
    from .runlock import pid_alive  # deferred: runlock imports config, not kernel

    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        return bool(pid_alive(pid))
    except Exception:  # pragma: no cover - liveness must never raise into a status read
        return False


def reconcile_liveness(job: dict) -> dict:
    """Downgrade a persisted ``running`` record whose process is gone.

    ``job.json`` says "running" from the moment the child is spawned. If the service is
    killed, or the child dies without the supervisor thread noticing (a crash, a
    container restart, ``kill -9``), nothing ever rewrites that field. Read literally it
    made a dead run look live forever: the projection said ``running`` and every resume
    answered 409 ``run_in_progress`` against a process that no longer exists.

    The pid is the only proof of life available to a reader, so it decides. No write:
    this is a projection, and the job record belongs to the supervisor.
    """
    if not isinstance(job, dict) or job.get("status") != "running":
        return job
    pid = job.get("pid")
    alive = process_alive(pid)
    job = dict(job)
    job["liveness"] = {"pid": pid, "alive": alive, "checkedAt": now_iso()}
    if not alive:
        job["status"] = "crashed"
        job["livenessReason"] = (
            "the job record says running but its process is gone; the service was "
            "restarted or the child died without the supervisor recording an exit"
            if isinstance(pid, int) and pid > 0 else
            "the job record says running but no child pid was ever recorded"
        )
    return job


def job_status(settings: Settings, run_id: str) -> dict | None:
    """In-memory view wins; the persisted record survives a service restart."""
    with _JOBS_LOCK:
        live = _JOBS.get(run_id)
    persisted = read_job(settings, run_id) or {}
    if live is None and not persisted:
        return None
    merged = dict(persisted)
    if live is not None:
        merged.update({k: v for k, v in live.items() if v is not None})
    return reconcile_liveness(merged)


def _supervise(settings: Settings, run_id: str, proc: subprocess.Popen, job: dict,
               log_handle=None, on_exit: Callable[[], None] | None = None) -> None:
    try:
        returncode = proc.wait()
    finally:
        if log_handle is not None:
            try:
                log_handle.close()
            except OSError:
                pass
    with _JOBS_LOCK:
        live = _JOBS.setdefault(run_id, {})
        live.update({"status": "exited", "returnCode": returncode, "finishedAt": now_iso()})
        snapshot = dict(live)
    persisted = read_job(settings, run_id) or job
    persisted.update(
        {"status": "exited", "returnCode": returncode, "finishedAt": snapshot["finishedAt"]}
    )
    try:
        write_job(settings, persisted)
    except OSError:
        pass
    finally:
        # The run is over: its per-run lock goes with it, whatever happened above.
        if on_exit is not None:
            on_exit()


def start_run(settings: Settings, *, run_id: str, manifest_path: Path, dry_run: bool,
              resume: bool = False, unit_timeout: int | None = None,
              run_timeout: int | None = None, escalation_wait: int | None = None,
              on_exit: Callable[[], None] | None = None) -> dict:
    """Launch runner.py and return the job record immediately.

    The child is detached from the request: a real run can hold the kernel's 10h run
    clock, so returning only after it finished would tie an HTTP request to a run.

    ``on_exit`` fires once the child has exited (normal exit, crash or kill) so the
    caller can drop its per-run lock. It hangs off the supervisor thread, not the
    request, because the request has returned long before the run ends.
    """
    settings.ensure_dirs()
    # Resolved before dispatch and recorded on the job, so "what did we grant the kernel"
    # is answerable afterwards instead of inferred from a log line.
    effective_wait = settings.escalation_wait_s if escalation_wait is None else int(escalation_wait)
    args = build_args(
        settings, manifest_path, run_id, dry_run=dry_run, resume=resume,
        unit_timeout=unit_timeout, run_timeout=run_timeout, escalation_wait=effective_wait,
    )
    log_file = log_path(settings, run_id)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    job = {
        "runId": run_id,
        "dryRun": dry_run,
        "resume": resume,
        "manifestPath": str(manifest_path),
        "args": args,
        "startedAt": now_iso(),
        "escalationWait": {"requested": escalation_wait, "effective": effective_wait},
        "status": "running",
        "pid": None,
        "returnCode": None,
        "finishedAt": None,
        "logPath": str(log_file),
    }
    if not settings.runner_path.is_file():
        job.update({"status": "failed_to_start", "error": f"runner.py not found at {settings.runner_path}",
                    "finishedAt": now_iso()})
        write_job(settings, job)
        with _JOBS_LOCK:
            _JOBS[run_id] = job
        return job

    handle = log_file.open("ab")
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(settings.kernel_dir),
            stdout=handle,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env=child_env(),
        )
    except OSError as exc:
        handle.close()
        job.update({"status": "failed_to_start", "error": f"{type(exc).__name__}: {exc}",
                    "finishedAt": now_iso()})
        write_job(settings, job)
        with _JOBS_LOCK:
            _JOBS[run_id] = job
        return job

    job["pid"] = proc.pid
    write_job(settings, job)
    with _JOBS_LOCK:
        _JOBS[run_id] = dict(job)
    threading.Thread(
        target=_supervise, args=(settings, run_id, proc, job, handle, on_exit),
        name=f"gaot-run-{run_id}", daemon=True,
    ).start()
    return job


def answer_inbox(settings: Settings, run_id: str, unit_id: str, reply: str) -> subprocess.CompletedProcess:
    """`inbox.py answer` — the kernel owns the inbox; the service only supplies a reply."""
    if not settings.inbox_cli.is_file():
        raise FileNotFoundError(f"inbox.py not found at {settings.inbox_cli}")
    return probe(
        [settings.python, str(settings.inbox_cli), "answer",
         "--run", run_id, "--unit", unit_id, "--reply", reply],
        settings.kernel_dir,
        settings.probe_timeout_s,
    )


def wait_for_exit(settings: Settings, run_id: str, timeout_s: float) -> dict | None:
    """Test/ops helper: poll the live job registry until the child exits."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        status = job_status(settings, run_id)
        if status and status.get("status") != "running":
            return status
        time.sleep(0.25)
    return job_status(settings, run_id)
