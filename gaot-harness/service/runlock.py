"""Advisory per-run lock — PRD §5 contract rule 4.

"One run at a time per run directory." Two dispatches against one directory do not
merely race, they destroy evidence: the kernel opens ``rationale.log`` with mode
``"w"`` and writes ``manifest.json`` with ``write_text``, while the ledger is
opened in append mode. So a second run in the same directory erases the first
run's rationale and manifest *and* interleaves its own entries into a ledger that
still verifies — a chain-valid record of two runs pretending to be one. The lock
exists so the second dispatch is refused rather than merged.

Scope: held from before ``runner.py`` is spawned until the child exits, and
released by the supervisor thread. Two layers, because either alone is not enough:

* an in-process registry, so two request threads in this service cannot both win;
* an exclusive lock file (``O_CREAT|O_EXCL``) under the service state dir, so a
  second service process cannot either. ``O_CREAT|O_EXCL`` is atomic on each
  filesystem this runs on; ``flock`` and ``msvcrt.locking`` are not portable
  across the two platforms it is started on.

A lock file left behind by a dead service is reclaimed, but only after proving
the holder is gone: its pid is dead, or this process no longer has the run in
flight. Age is deliberately not used — a unit may legitimately hold a run for
hours, and reclaiming on age would double-dispatch a live run.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings

_MUTEX = threading.Lock()
_HELD: dict[str, dict] = {}

_RUNNING_STATUSES = {"running"}


class RunInProgress(RuntimeError):
    """A dispatch for this run id is already in flight."""

    def __init__(self, run_id: str, holder: dict | None = None):
        super().__init__(f"run {run_id!r} is already in flight")
        self.run_id = run_id
        self.holder = holder or {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def lock_path(settings: Settings, run_id: str) -> Path:
    return settings.locks_dir / f"{run_id}.lock"


# --------------------------------------------------------------------------- liveness


def pid_alive(pid: int) -> bool:
    """Is this pid a live process? Never signals it, never needs psutil."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_pid_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True          # exists, owned by another user
    except OSError:
        return False
    return True


def _windows_pid_alive(pid: int) -> bool:
    # os.kill(pid, 0) is unsafe here: on Windows Python maps it to
    # TerminateProcess, which would kill the process it is meant to inspect.
    import ctypes
    from ctypes import wintypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True       # cannot tell ⇒ assume alive, refuse rather than steal
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


# --------------------------------------------------------------------------- record io


def _read_record(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        # A leftover we could not remove is not a licence to proceed: the caller
        # re-reads the file and refuses if it is still there.
        pass


def _stale(settings: Settings, run_id: str, record: dict) -> bool:
    pid = record.get("pid")
    if not pid or not pid_alive(pid):
        return True
    if int(pid) != os.getpid():
        return False          # another live service process is holding it
    # Same process, but not in this process's registry: a leftover from an attempt
    # that never reached dispatch. Only the run's own job record may clear it.
    from .kernel import read_job  # deferred: kernel imports config, not runlock

    job = read_job(settings, run_id)
    if not job:
        return True
    return (job.get("status") or "") not in _RUNNING_STATUSES


# --------------------------------------------------------------------------- lock


def holder(settings: Settings, run_id: str) -> dict | None:
    with _MUTEX:
        live = _HELD.get(run_id)
    if live:
        return dict(live)
    record = _read_record(lock_path(settings, run_id))
    return record or None


def is_held(settings: Settings, run_id: str) -> bool:
    """True when a dispatch for this run would be refused right now."""
    with _MUTEX:
        if run_id in _HELD:
            return True
        record = _read_record(lock_path(settings, run_id))
    if not record:
        return False
    return not _stale(settings, run_id, record)


class RunLock:
    """An acquired advisory lock. Hold the object; release it when the run ends."""

    def __init__(self, settings: Settings, run_id: str):
        self.settings = settings
        self.run_id = run_id
        self.path = lock_path(settings, run_id)
        self._record: dict = {}
        self._held = False

    def acquire(self) -> "RunLock":
        with _MUTEX:
            live = _HELD.get(self.run_id)
            if live:
                raise RunInProgress(self.run_id, dict(live))
            self.path.parent.mkdir(parents=True, exist_ok=True)
            record = {
                "runId": self.run_id,
                "pid": os.getpid(),
                "thread": threading.current_thread().name,
                "acquiredAt": now_iso(),
            }
            for _attempt in (1, 2):
                try:
                    fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                except FileExistsError:
                    existing = _read_record(self.path)
                    if not _stale(self.settings, self.run_id, existing):
                        raise RunInProgress(self.run_id, existing)
                    _unlink(self.path)      # proven dead ⇒ reclaim and try once more
                    continue
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(record, handle, sort_keys=True)
                    handle.flush()
                    os.fsync(handle.fileno())
                _HELD[self.run_id] = record
                self._record = record
                self._held = True
                return self
            raise RunInProgress(self.run_id, _read_record(self.path) or {})

    def release(self) -> bool:
        """Release. Idempotent: a resumed run's supervisor may race a request path."""
        with _MUTEX:
            if not self._held:
                return False
            self._held = False
            _HELD.pop(self.run_id, None)
            current = _read_record(self.path)
            if (current and current.get("pid") == os.getpid()
                    and current.get("acquiredAt") == self._record.get("acquiredAt")):
                _unlink(self.path)
            return True

    def __enter__(self) -> "RunLock":
        return self.acquire()

    def __exit__(self, *_exc) -> None:
        self.release()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        state = "held" if self._held else "released"
        return f"<RunLock {self.run_id} {state}>"
