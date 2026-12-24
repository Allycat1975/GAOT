#!/usr/bin/env python
"""Run exactly one test file in its own interpreter and emit a machine-readable result.

This exists because ``python -m unittest <path>`` cannot load files whose path contains
characters that are illegal in a Python module name -- and the harness directory is
``gaot-harness``, which contains a dash. It also copes with test files that lack an
``if __name__ == "__main__"`` block.

Contract: the last line on stdout is ``@@RESULT {json}``. Everything before it is the
normal unittest output (verbosity 2), so a failing suite is still readable by a human.

A suite that runs past its deadline (``--timeout``, or ``GAOT_SUITE_TIMEOUT``, default
180s) is cut short: the still-running test is abandoned, its stack is dumped, and a
``@@RESULT`` line with ``"timed_out": true`` is emitted anyway, so one hanging test file
cannot stall the gate. A timeout counts as a failure.

Invoked only by tests/run_all.py. Exit code is 0 when the file's suite passed.
"""
from __future__ import annotations

import argparse
import faulthandler
import importlib.util
import json
import os
import re
import sys
import threading
import time
import traceback
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent          # gaot-harness/tests
HARNESS_ROOT = HERE.parent                      # gaot-harness
REPO_ROOT = HARNESS_ROOT.parent                 # genesis_holdings


def emit(payload: dict) -> None:
    print("@@RESULT " + json.dumps(payload))


def default_timeout() -> float:
    """Per-file deadline in seconds: ``GAOT_SUITE_TIMEOUT`` if sane, else 180."""
    try:
        return float(os.environ.get("GAOT_SUITE_TIMEOUT") or 180.0)
    except ValueError:
        return 180.0


class _ProgressResult(unittest.TextTestResult):
    """Keeps a handle on the live result, so a run the watchdog abandons can still say
    how many tests it had started before it stopped."""

    current: "_ProgressResult | None" = None

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _ProgressResult.current = self


def _package_import(path: Path) -> tuple[Path, str] | None:
    """Return (sys_path_root, dotted_name) if this file lives in a regular package.

    A test that does ``from .support import ...`` only works if it is imported as part of
    its package (``service.tests.test_api``), not as a standalone file. Walk up while the
    directory is a package -- i.e. has an ``__init__.py`` -- and use that as the import
    root. Returns None for loose test files, which are loaded by path instead.
    """
    chain: list[Path] = []
    current = path.parent
    while (current / "__init__.py").is_file():
        chain.append(current)
        current = current.parent
    if not chain:
        return None
    parts = [directory.name for directory in reversed(chain)] + [path.stem]
    if not all(part.isidentifier() for part in parts):
        return None
    return current, ".".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run one test file and emit a machine-readable @@RESULT line.")
    parser.add_argument("path", help="the test file to run")
    parser.add_argument("--timeout", type=float, default=default_timeout(), metavar="SECONDS",
                        help="cut the file off after this many seconds "
                             "(default: GAOT_SUITE_TIMEOUT, else 180)")
    args = parser.parse_args()

    path = Path(args.path).resolve()
    timeout = args.timeout
    if not path.is_file():
        emit({"path": str(path), "tests": 0, "failures": 0, "errors": 1, "skipped": 0,
              "load_error": True, "timed_out": False, "seconds": 0.0,
              "detail": "file not found"})
        return 1

    # Import roots, most specific first: the test's own directory, then the harness root
    # (so ``service.app`` resolves as a namespace package), then the repo root (so
    # ``_warehouse.tools.gaot1.runner`` resolves).
    for entry in (str(path.parent), str(HARNESS_ROOT), str(REPO_ROOT)):
        if entry not in sys.path:
            sys.path.insert(0, entry)

    started = time.perf_counter()
    deadline = started + timeout

    def load_suite() -> unittest.TestSuite:
        packaged = _package_import(path)
        if packaged is not None:
            import_root, mod_name = packaged
            if str(import_root) not in sys.path:
                sys.path.insert(0, str(import_root))
            module = importlib.import_module(mod_name)
        else:
            mod_name = "gaot_suite_" + re.sub(r"\W", "_", str(path))
            spec = importlib.util.spec_from_file_location(mod_name, path)
            if spec is None or spec.loader is None:
                raise ImportError(f"cannot build an import spec for {path}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            spec.loader.exec_module(module)
        return unittest.TestLoader().loadTestsFromModule(module)

    holder: dict = {}

    def work() -> None:
        """Importing a test file runs its module-level code, which can hang too, so the
        deadline covers loading as well as running."""
        try:
            holder["suite"] = suite = load_suite()
        except BaseException:                  # noqa: BLE001 - a load failure is a result
            holder["detail"] = traceback.format_exc()
            return
        if suite.countTestCases():
            runner.run(suite)

    runner = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, buffer=False,
                                     resultclass=_ProgressResult)
    worker = threading.Thread(target=work, daemon=True, name="suite:" + path.name)
    worker.start()
    worker.join(max(0.0, deadline - time.perf_counter()))

    if worker.is_alive():
        live = _ProgressResult.current
        faulthandler.dump_traceback(sys.stdout)   # where the abandoned test is stuck
        emit({
            "path": str(path),
            "tests": live.testsRun if live else 0,
            "failures": len(live.failures) if live else 0,
            "errors": len(live.errors) if live else 0,
            "skipped": len(live.skipped) if live else 0,
            "load_error": False,
            "timed_out": True,
            "seconds": round(time.perf_counter() - started, 3),
            "detail": f"timed out after {timeout:g}s",
        })
        sys.stdout.flush()
        os._exit(1)                  # the worker is still inside a test; nothing to save

    if "detail" in holder:                       # the file did not import
        detail = holder["detail"]
        print(detail, file=sys.stderr)
        emit({"path": str(path), "tests": 0, "failures": 0, "errors": 1, "skipped": 0,
              "load_error": True, "timed_out": False,
              "seconds": round(time.perf_counter() - started, 3),
              "detail": detail.strip().splitlines()[-1]})
        return 1

    if holder["suite"].countTestCases() == 0:
        emit({"path": str(path), "tests": 0, "failures": 0, "errors": 0, "skipped": 0,
              "load_error": False, "timed_out": False,
              "seconds": round(time.perf_counter() - started, 3),
              "detail": "module defines no tests"})
        return 0

    result = _ProgressResult.current
    if result is None:                          # the runner never got as far as a test
        emit({"path": str(path), "tests": 0, "failures": 0, "errors": 1, "skipped": 0,
              "load_error": False, "timed_out": False,
              "seconds": round(time.perf_counter() - started, 3),
              "detail": "suite runner stopped before reporting"})
        return 1
    emit({
        "path": str(path),
        "tests": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "load_error": False,
        "timed_out": False,
        "seconds": round(time.perf_counter() - started, 3),
        "detail": "",
    })
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
