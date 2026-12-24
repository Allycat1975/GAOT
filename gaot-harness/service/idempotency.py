"""Idempotency-Key registry — PRD §5 contract rule 3.

Every ``POST /v1/runs`` carries an ``Idempotency-Key``. The same key returns the
run it already started; it never starts a second one. Without this, a retried
submission is indistinguishable from a new run, and two runs in the same second
collide on a second-granular run id and merge into one ledger.

Durability is the point: the mapping lives in a JSON file under the service state
dir, so a restarted service still answers a retry with the original ``runId``
rather than dispatching the work again.

Two properties this file is responsible for, both fail-closed:

* **One claim per key.** Read-modify-write happens under an exclusive lock file
  (``O_CREAT|O_EXCL``), so two service processes cannot both claim a key.
* **No truncation.** The registry is replaced atomically (temp file + ``os.replace``),
  so a kill mid-write cannot leave half a file. A registry that fails to parse is an
  error, never silently empty — an empty registry forgets every key and re-runs work.
"""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import Settings
from .runlock import pid_alive

FORMAT_VERSION = 1
STATE_IN_PROGRESS = "in_progress"
STATE_STARTED = "started"

# An admission that never completed and whose process is gone (or which has sat
# this long in a still-live process) is a crash, not a queue. It may be reclaimed,
# because nothing was dispatched and no run id was handed to the caller.
IN_PROGRESS_TIMEOUT_S = 300

_MUTEX = threading.Lock()


class KeyReuse(RuntimeError):
    """Same key, different request. Returning the old run would answer the wrong question."""

    def __init__(self, key: str, entry: dict):
        super().__init__(f"Idempotency-Key {key!r} was used for a different request")
        self.key = key
        self.entry = entry


class KeyInProgress(RuntimeError):
    """Same key, earlier request still being admitted."""

    def __init__(self, key: str, entry: dict):
        super().__init__(f"Idempotency-Key {key!r} is already being admitted")
        self.key = key
        self.entry = entry


class StoreBusy(RuntimeError):
    """The registry could not be locked or read; refusing beats double-dispatching."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class IdempotencyStore:
    """key -> runId, persisted under the service state dir."""

    def __init__(self, settings: Settings, lock_timeout_s: float = 10.0):
        self.path = settings.idempotency_path
        self.lock_path = self.path.with_suffix(".lock")
        self.lock_timeout_s = lock_timeout_s

    # ---------------------------------------------------------------- public

    def lookup(self, key: str) -> dict | None:
        with self._locked():
            return self._read()["keys"].get(key)

    def claim(self, key: str, fingerprint: str) -> dict | None:
        """Take ownership of ``key``.

        Returns the finished entry when this key already started a run (the caller
        replays it), ``None`` when this caller now owns the key, and raises when the
        key belongs to a different request or to an admission still in flight.
        """
        with self._locked():
            data = self._read()
            entry = data["keys"].get(key)
            if entry:
                if entry.get("fingerprint") != fingerprint:
                    raise KeyReuse(key, entry)
                if entry.get("state") == STATE_STARTED:
                    return entry
                if not _claimable(entry):
                    raise KeyInProgress(key, entry)
                started_at = entry.get("createdAt") or now_iso()
            else:
                started_at = now_iso()
            data["keys"][key] = {
                "state": STATE_IN_PROGRESS,
                "fingerprint": fingerprint,
                "pid": os.getpid(),
                "createdAt": started_at,
                "updatedAt": now_iso(),
            }
            self._write(data)
            return None

    def complete(self, key: str, run_id: str, response: dict[str, Any]) -> dict:
        """Record the run this key produced. From here the key is replayable forever."""
        with self._locked():
            data = self._read()
            entry = dict(data["keys"].get(key) or {})
            entry.update({
                "state": STATE_STARTED,
                "runId": run_id,
                "response": response,
                "updatedAt": now_iso(),
            })
            entry.pop("pid", None)
            data["keys"][key] = entry
            self._write(data)
            return entry

    def abandon(self, key: str) -> bool:
        """Give the key back after a failure that dispatched nothing."""
        with self._locked():
            data = self._read()
            entry = data["keys"].get(key)
            if entry and entry.get("state") == STATE_IN_PROGRESS:
                data["keys"].pop(key, None)
                self._write(data)
                return True
            return False

    # ---------------------------------------------------------------- internals

    def _read(self) -> dict:
        if not self.path.is_file():
            return {"version": FORMAT_VERSION, "keys": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise StoreBusy(f"idempotency registry unreadable at {self.path}: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("keys"), dict):
            raise StoreBusy(f"idempotency registry at {self.path} is not a key map")
        return data

    def _write(self, data: dict) -> None:
        data["version"] = FORMAT_VERSION
        data["updatedAt"] = now_iso()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Exclusive registry lock: thread mutex plus an on-disk O_EXCL lock file."""
        with _MUTEX:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            deadline = time.monotonic() + self.lock_timeout_s
            fd = None
            while fd is None:
                try:
                    fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                except FileExistsError:
                    record = _read_json(self.lock_path)
                    if record and not pid_alive(record.get("pid", 0)):
                        _unlink(self.lock_path)   # holder died mid-write
                        continue
                    if time.monotonic() >= deadline:
                        raise StoreBusy(
                            f"idempotency registry lock held at {self.lock_path}"
                        ) from None
                    time.sleep(0.01)
            try:
                os.write(fd, json.dumps({"pid": os.getpid(), "at": now_iso()}).encode("utf-8"))
                yield
            finally:
                try:
                    os.close(fd)
                finally:
                    _unlink(self.lock_path)


def _claimable(entry: dict) -> bool:
    if not pid_alive(entry.get("pid", 0)):
        return True
    stamp = entry.get("updatedAt") or entry.get("createdAt")
    if not stamp:
        return False
    try:
        age = datetime.now(timezone.utc).timestamp() - datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return False
    return age > IN_PROGRESS_TIMEOUT_S


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass
