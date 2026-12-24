"""Shared fixtures for the service tests.

Every dispatch in this suite runs against a **throwaway kernel tree**, never against
``_warehouse/tools/gaot1/runs/``. That directory is run evidence: a suite that creates
run directories in it pollutes the corpus it is meant to read, and leaves the next
reader unable to tell a test artefact from a real run.
"""

from __future__ import annotations

import atexit
import json
import os
import secrets
import shutil
import sys
import time
import uuid
from pathlib import Path

from service.config import DEFAULT_KERNEL_DIR, REPO_ROOT, Settings

# The resume fixtures build legacy unkeyed dry-run ledgers; the kernel requires this
# explicit migration lever before it will resume them. Production does not set it.
os.environ.setdefault("GAOT_LEDGER_LEGACY_OK", "1")

TOKEN = "w1-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
REAL_RUN_ID = "GAOT-PRD-EXEC-20260909-R1"

# Kernel trees made for tests, removed when the interpreter exits so a failing test
# cannot leave a corpus behind.
_TREES: list[Path] = []
_TREE_PREFIX = ".gaot1_test_"
_STALE_AFTER_S = 2 * 60 * 60


@atexit.register
def _cleanup_trees() -> None:
    while _TREES:
        _remove_tree(_TREES.pop())


def _remove_tree(path: Path) -> bool:
    """Delete a test tree, tolerating Windows holding it open for a moment.

    A kernel child that is still exiting keeps its cwd (the tree) busy, so the final
    ``rmdir`` can fail even after the contents are gone. Retry briefly, then give up:
    a leftover is pruned by the next run rather than failing the suite.
    """
    if not path.exists():
        return True
    for attempt in range(4):
        try:
            shutil.rmtree(path)
            return True
        except OSError:
            time.sleep(0.15 * (attempt + 1))
    return not path.exists()


def _prune_stale_trees() -> None:
    """Remove test trees a previous run could not delete (it was killed, or a child held it)."""
    tools = REPO_ROOT / "_warehouse" / "tools"
    if not tools.is_dir():
        return
    cutoff = time.time() - _STALE_AFTER_S
    for child in tools.glob(f"{_TREE_PREFIX}*"):
        try:
            if child.is_dir() and child.stat().st_mtime < cutoff:
                _remove_tree(child)
        except OSError:
            continue


def kernel_tree() -> Path:
    """A fresh kernel tree that behaves like the real one, with an empty corpus.

    ``runner.py`` derives ``GENESIS_ROOT = Path(__file__).parents[2]`` and imports the
    ``_warehouse.tools.*`` modules relative to it, so the copy has to sit at the same
    depth as ``_warehouse/tools/gaot1`` for a real dispatch to work. Its ``runs/`` and
    ``inbox/`` are new and empty; nothing here can reach the production corpus.

    Dot-prefixed so it does not show up in a plain ``ls`` of the tools directory.
    """
    _prune_stale_trees()
    root = REPO_ROOT / "_warehouse" / "tools" / f"{_TREE_PREFIX}{uuid.uuid4().hex[:10]}"
    root.mkdir(parents=True, exist_ok=False)
    _TREES.append(root)
    for source in sorted(DEFAULT_KERNEL_DIR.iterdir()):
        if source.is_file() and source.suffix in {".py", ".json"}:
            shutil.copy2(source, root / source.name)
    (root / "runs").mkdir()
    for state in ("open", "answered", "closed"):
        (root / "inbox" / state).mkdir(parents=True, exist_ok=True)
    return root


def production_runs_snapshot() -> dict[str, tuple[int, int]]:
    """Identity of the production corpus, for "nothing was written here" assertions."""
    root = DEFAULT_KERNEL_DIR / "runs"
    if not root.is_dir():
        return {}
    return {child.name: (child.stat().st_mtime_ns, child.stat().st_size)
            for child in root.iterdir()}


def idempotent_headers(key: str | None = None) -> dict:
    """AUTH plus the mandatory Idempotency-Key (PRD §5 rule 3).

    Each call invents a fresh key, because separate submissions must be separate
    runs. A test that wants a *retry* passes the same key twice on purpose.
    """
    return {**AUTH, "Idempotency-Key": key or f"w1-{secrets.token_hex(8)}"}


# A manifest that the kernel's licence gate admits (security_auditor is FULL) and
# whose boundary already exists, so a dry run writes nothing into the workspace.
DRY_UNIT = {
    "work_unit": "WU-W1-HTTP",
    "role": "security_auditor",
    "avatar": "security_auditor",
    "expected_owner": "ceo_genesis_holdings",
    "boundary": "docs",
    "rationale": "W1 service-surface proof: the kernel is dispatchable over HTTP.",
    "task": "Prove the harness can start a dry run. Do not write anything.",
    "definition_of_done": ["the run directory exists", "the ledger has run/end"],
    "worker": "hermes_rlm",
    "output_file": "docs/W1_HTTP_PROOF.md",
}


def make_settings(tmp: Path, **overrides) -> Settings:
    """Settings bound to a throwaway kernel tree unless the caller brings its own.

    ``kernel_dir`` used to default to the production tree, so every dispatch test wrote
    real run directories into ``_warehouse/tools/gaot1/runs/``. Now the default is a
    fresh temp corpus; a caller that wants a specific tree (a copy, a stub) passes one.
    """
    values = {
        "token": TOKEN,
        "kernel_dir": kernel_tree(),
        "state_dir": tmp / "state",
        "manifest_root": tmp,
        "python": sys.executable,
    }
    values.update(overrides)
    return Settings(**values)


def write_anchor(settings, run_id: str, run_dir: Path) -> None:
    """Append the local anchor record the kernel requires before a resume is eligible."""
    from datetime import datetime, timezone

    ledger_path = run_dir / "ledger.jsonl"
    lines = [line for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    last = json.loads(lines[-1])
    anchor_path = settings.repo_root / "_anchors" / "ledger_anchors.jsonl"
    anchor_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "certified": False,
        "head_hash": last["entry_hash"],
        "kind": "local-file",
        "on_chain": False,
        "phase": "run_start",
        "published_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "seq": last["seq"],
        "witness": "local-only",
    }
    with anchor_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def write_manifest(tmp: Path, name: str = "workunits_w1.json", units: list | None = None,
                   **extra) -> Path:
    payload = {"units": units or [dict(DRY_UNIT)]}
    payload.update(extra)
    path = tmp / name
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def copy_run(tmp: Path, run_id: str = REAL_RUN_ID) -> Path:
    """Copy a real run into a throwaway kernel tree (the original is never touched)."""
    source = DEFAULT_KERNEL_DIR / "runs" / run_id
    if not source.is_dir():
        raise unittest_skip(f"reference run {run_id} not present")
    target = tmp / "kernel" / "runs" / run_id
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    return target


def unittest_skip(reason: str):
    import unittest

    return unittest.SkipTest(reason)


def fake_inbox_kernel(tmp: Path) -> Path:
    """A kernel dir holding only inbox.py (copied) and an empty inbox.

    ``inbox.py`` resolves its queue from ``Path(__file__).parent / "inbox"``, so a copy
    in a scratch tree keeps the real inbox untouched while still exercising the CLI.
    """
    root = tmp / "inbox-kernel"
    (root / "inbox" / "open").mkdir(parents=True, exist_ok=True)
    (root / "inbox" / "answered").mkdir(parents=True, exist_ok=True)
    (root / "inbox" / "closed").mkdir(parents=True, exist_ok=True)
    shutil.copy2(DEFAULT_KERNEL_DIR / "inbox.py", root / "inbox.py")
    return root


QUESTION_MD = """# WU-E1 needs a decision

- **run**: `RUN-X`
- **role**: `security_auditor`
- **raised**: 2026-10-26 12:00:00 UTC

## Question

Should the findings include the credentials inventory?

## Options

1. Include it
2. Exclude it

_Reply with the option number, or free text if none fit._

## What it was doing

Summarising the security review.

## Where it resumes

Resume WU-E1 in docs

---

**To answer:** write your reply at the bottom of this file and move it to
`inbox/answered/QUESTION_RUN-X_WU-E1.md`, or run:

```powershell
python inbox.py answer --run RUN-X --unit WU-E1 --reply "your answer"
```
"""


def poll(predicate, timeout: float = 120.0, interval: float = 0.3):
    """Wait for a predicate; a missing file mid-poll is a "not yet", not a failure."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            value = predicate()
        except Exception:
            value = None
        if value:
            return value
        time.sleep(interval)
    try:
        return predicate()
    except Exception:
        return None
