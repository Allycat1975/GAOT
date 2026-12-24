#!/usr/bin/env python
"""Discover and run every GAOT harness unittest suite -- the implementation behind `verify`.

Rules this runner enforces, in order of importance:

1. A declared suite that does not exist is a FAILURE, not a skip. The five workstream
   directories are declared up front, so "another agent has not landed yet" shows up as
   MISSING and a non-zero exit. A verifier that passes because it found nothing is worse
   than no verifier.
2. A declared suite with zero tests is EMPTY, and EMPTY is red. A directory that exists
   but proves nothing is not progress.
3. Zero tests discovered overall is a non-zero exit.
4. Each test file runs in its own interpreter, so one suite's imports cannot mask or
   crash a sibling's, and a hard hang costs one timeout instead of the whole run.

Usage:
    python tests/run_all.py                # everything
    python tests/run_all.py --only gates   # one or more components
    python tests/run_all.py --list         # what is declared, no execution

Exit codes: 0 all green | 1 a suite ran and failed | 2 a declared suite is missing,
empty, or nothing ran at all.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from _suite_runner import default_timeout

HERE = Path(__file__).resolve().parent
HARNESS_ROOT = HERE.parent
REPO_ROOT = HARNESS_ROOT.parent
BOOTSTRAP = HERE / "_suite_runner.py"

# Nothing under these belongs in a test run.
SKIP_DIRS = {
    "__pycache__", ".venv", "venv", ".git", "node_modules", ".pytest_cache",
    ".runtime", "runs", "artifacts", ".mypy_cache", ".ruff_cache",
    # Deferred test modules named by the owning tool as NOT implemented yet
    # (ruling_bindings/tests/pending/README.md). They are documentation of a gap,
    # not suites; running them would fail on the missing feature, not the release.
    "pending",
}

# The kernel's own contract suites, in the repository's top-level tests/ directory.
# These are the existing checks that import and exercise _warehouse/tools/gaot1 directly.
# Deliberately a closed list: tests/ also holds 25 unrelated suites that are red in this
# environment for reasons that have nothing to do with the kernel (missing psycopg, etc.),
# and folding those into `verify` would make the gate meaningless. See README "scope".
KERNEL_SUITES = (
    "tests/test_gaot_adversarial.py",
    "tests/test_operational_closure_surfaces.py",
)


@dataclass
class Group:
    """A named component whose test files are discovered under one root."""

    name: str
    root: Path
    role: str
    files: list[Path] = field(default_factory=list)
    missing_reason: str = ""


@dataclass
class FileResult:
    path: Path
    tests: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    seconds: float = 0.0
    status: str = "PASS"
    output: str = ""
    detail: str = ""


def discover(root: Path, *, pattern: str = "test_*.py") -> list[Path]:
    if not root.is_dir():
        return []
    found: list[Path] = []
    for candidate in root.rglob(pattern):
        if not candidate.is_file():
            continue
        if any(part in SKIP_DIRS for part in candidate.relative_to(root).parts):
            continue
        if candidate.name.startswith("_"):
            continue
        found.append(candidate)
    return sorted(found)


def declared_groups() -> list[Group]:
    groups = [
        Group("service", HARNESS_ROOT / "service", "W1 FastAPI service"),
        Group("adapter", HARNESS_ROOT / "adapter", "W2 Mycelium adapter"),
        Group("contract", HARNESS_ROOT / "contract", "W3 run contract + verifier"),
        Group("gates", HARNESS_ROOT / "gates", "W4 pure gate functions"),
        Group("benchmark", HARNESS_ROOT / "benchmark", "W7 per-role benchmark"),
        Group("harness", HARNESS_ROOT / "tests", "W8 runner, CI, kernel interface"),
        Group("oracle", REPO_ROOT / "factory" / "oracle" / "tests", "G-02 oracle panel"),
        Group("ruling", REPO_ROOT / "_warehouse" / "tools" / "ruling_bindings" / "tests",
              "G-03 ruling-to-code bindings checker"),
    ]

    for group in groups:
        if not group.root.is_dir():
            group.missing_reason = "directory does not exist"
            continue
        group.files = discover(group.root)
        if not group.files:
            group.missing_reason = "directory exists but contains no test_*.py"

    kernel = Group("kernel", REPO_ROOT / "tests", "kernel contract checks (pre-existing)")
    missing = []
    for relative in KERNEL_SUITES:
        candidate = REPO_ROOT / relative
        if candidate.is_file():
            kernel.files.append(candidate)
        else:
            missing.append(relative)
    if missing:
        kernel.missing_reason = "missing: " + ", ".join(missing)
    groups.append(kernel)
    return groups


def run_file(path: Path, timeout: float) -> FileResult:
    result = FileResult(path=path)
    started = time.perf_counter()
    # The child enforces the same deadline itself and prints a @@RESULT line when it gives
    # up; this outer limit only exists for a child that is wedged in C code, so it gets a
    # grace period to emit that line first.
    try:
        proc = subprocess.run(
            [sys.executable, str(BOOTSTRAP), str(path), "--timeout", f"{timeout:g}"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 30,
        )
    except subprocess.TimeoutExpired:
        result.status = "TIMEOUT"
        result.seconds = time.perf_counter() - started
        result.detail = f"exceeded {timeout:.0f}s"
        result.errors = 1
        print("@@RESULT " + json.dumps({
            "path": str(path), "tests": 0, "failures": 0, "errors": 1, "skipped": 0,
            "load_error": False, "timed_out": True,
            "seconds": round(result.seconds, 3), "detail": result.detail}))
        return result
    except OSError as exc:                      # interpreter missing, path too long, ...
        result.status = "ERROR"
        result.seconds = time.perf_counter() - started
        result.detail = f"could not start: {exc}"
        return result

    result.seconds = time.perf_counter() - started
    result.output = (proc.stdout or "") + (proc.stderr or "")

    payload = None
    for line in reversed((proc.stdout or "").splitlines()):
        if line.startswith("@@RESULT "):
            try:
                payload = json.loads(line[len("@@RESULT "):])
            except json.JSONDecodeError:
                payload = None
            break
    if payload is not None:                    # echo it: the gate log carries one per file
        print(line)

    if payload is None:
        result.status = "ERROR"
        result.detail = "suite produced no result line (crashed interpreter?)"
        return result

    result.tests = int(payload.get("tests", 0))
    result.failures = int(payload.get("failures", 0))
    result.errors = int(payload.get("errors", 0))
    result.skipped = int(payload.get("skipped", 0))
    result.detail = str(payload.get("detail") or "")

    if payload.get("timed_out"):
        result.status = "TIMEOUT"
    elif payload.get("load_error"):
        result.status = "ERROR"
    elif payload.get("tests", 0) == 0 and result.errors == 0:
        result.status = "EMPTY"
    elif result.failures or result.errors or proc.returncode != 0:
        result.status = "FAIL"
    else:
        result.status = "PASS"
    return result


def run_group(group: Group, timeout: float) -> list[FileResult]:
    return [run_file(path, timeout) for path in group.files]


def print_table(rows: list[tuple[Group, list[FileResult]]]) -> None:
    header = f"{'SUITE':<10} {'FILES':>5} {'TESTS':>5} {'PASS':>5} {'FAIL':>5} {'ERR':>4} {'SKIP':>4} {'TIME':>8}  STATUS"
    print()
    print(header)
    print("-" * len(header))
    for group, results in rows:
        if not results:
            print(f"{group.name:<10} {0:>5} {'-':>5} {'-':>5} {'-':>5} {'-':>4} {'-':>4} {'-':>8}  MISSING")
            continue
        tests = sum(r.tests for r in results)
        failures = sum(r.failures for r in results)
        errors = sum(r.errors for r in results)
        skipped = sum(r.skipped for r in results)
        passed = sum(max(0, r.tests - r.failures - r.errors - r.skipped) for r in results)
        seconds = sum(r.seconds for r in results)
        if any(r.status in ("FAIL", "ERROR", "TIMEOUT") for r in results):
            status = "FAIL"
        elif all(r.status == "EMPTY" for r in results) or tests == 0:
            status = "EMPTY"
        else:
            status = "PASS"
        print(f"{group.name:<10} {len(results):>5} {tests:>5} {passed:>5} {failures:>5} "
              f"{errors:>4} {skipped:>4} {seconds:>7.2f}s  {status}")
    print("-" * len(header))


def print_problems(rows: list[tuple[Group, list[FileResult]]], *, verbose: bool) -> None:
    structural = [(g, g.missing_reason) for g, r in rows if not r]
    failing = [(g, r) for g, results in rows for r in results
               if r.status in ("FAIL", "ERROR", "TIMEOUT", "EMPTY")]

    if structural:
        print("\nMISSING / EMPTY SUITES (these are failures, not skips):")
        for group, reason in structural:
            print(f"  - {group.name:<10} {group.root}  [{reason}]  ({group.role})")

    if failing:
        print("\nFAILING SUITES:")
        for group, result in failing:
            relative = result.path.relative_to(REPO_ROOT) if REPO_ROOT in result.path.parents else result.path
            print(f"  - {group.name:<10} {relative}  {result.status}"
                  f" ({result.tests} tests, {result.failures} fail, {result.errors} err)"
                  + (f"  {result.detail}" if result.detail else ""))
            if verbose and result.output.strip():
                body = result.output.strip().splitlines()
                tail = body if len(body) <= 120 else body[:60] + ["..."] + body[-60:]
                print("\n".join("      " + line for line in tail))


def local_path(raw: str) -> Path:
    """Turn a command-line path into a Path native Python can write.

    Under git-bash an MSYS path like ``/c/Users/...`` reaches a native Windows Python
    unchanged, and ``Path('/c/Users/x')`` then means ``C:\\c\\Users\\x`` -- a file nobody
    will find. Translate the common form instead of silently writing to the wrong place.
    """
    if os.name == "nt":
        match = re.match(r"^/([A-Za-z])(/.*)$", raw)
        if match:
            return Path(match.group(1).upper() + ":" + match.group(2))
    return Path(raw)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run every GAOT harness unittest suite and fail on anything missing.")
    parser.add_argument("--only", default="", metavar="NAMES",
                        help="comma-separated component names (see --list)")
    parser.add_argument("--list", action="store_true", help="print declared suites and exit")
    parser.add_argument("--timeout", type=float, default=default_timeout(), metavar="SECONDS",
                        help="per test file, and how long a file may hang before it is "
                             "abandoned (default: GAOT_SUITE_TIMEOUT, else 180)")
    parser.add_argument("--verbose", action="store_true", help="show output of failing files")
    parser.add_argument("--json", metavar="PATH", help="also write a machine-readable report")
    args = parser.parse_args()

    groups = declared_groups()

    if args.list:
        for group in groups:
            count = len(group.files)
            state = "OK" if group.files and not group.missing_reason else (group.missing_reason or "OK")
            print(f"{group.name:<10} {group.root}  files={count}  {state}  ({group.role})")
        return 0

    selected = [name.strip() for name in args.only.split(",") if name.strip()]
    if selected:
        unknown = sorted(set(selected) - {g.name for g in groups})
        if unknown:
            print(f"unknown suite(s): {', '.join(unknown)}", file=sys.stderr)
            print(f"declared: {', '.join(g.name for g in groups)}", file=sys.stderr)
            return 64
        groups = [g for g in groups if g.name in selected]

    print(f"GAOT harness verification -- {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"root:   {HARNESS_ROOT}")
    print(f"python: {sys.version.split()[0]}  ({sys.executable})")

    started = time.perf_counter()
    rows: list[tuple[Group, list[FileResult]]] = []
    for group in groups:
        if not group.files:
            rows.append((group, []))
            continue
        print(f"  running {group.name} ({len(group.files)} file(s)) ...", flush=True)
        rows.append((group, run_group(group, args.timeout)))
    elapsed = time.perf_counter() - started

    print_table(rows)
    print_problems(rows, verbose=args.verbose)

    total_tests = sum(r.tests for _, results in rows for r in results)
    # A file the watchdog abandoned is a failure, even if every test it reached passed.
    total_failures = sum(r.failures + r.errors + (r.status == "TIMEOUT")
                         for _, results in rows for r in results)
    total_skipped = sum(r.skipped for _, results in rows for r in results)
    structural_problems = [(group, group.missing_reason) for group, results in rows if not results]
    empty_suites = [(group, result) for group, results in rows
                    for result in results if result.status == "EMPTY"]

    if args.json:
        report = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "harness_root": str(HARNESS_ROOT),
            "python": sys.version.split()[0],
            "elapsed_seconds": round(elapsed, 3),
            "totals": {"tests": total_tests, "failures": total_failures,
                       "skipped": total_skipped, "missing_suites": len(structural_problems)},
            "suites": [
                {
                    "name": group.name,
                    "root": str(group.root),
                    "missing_reason": group.missing_reason,
                    "files": [
                        {"path": str(r.path), "tests": r.tests, "failures": r.failures,
                         "errors": r.errors, "skipped": r.skipped,
                         "seconds": round(r.seconds, 3), "status": r.status}
                        for r in results
                    ],
                }
                for group, results in rows
            ],
        }
        destination = local_path(args.json)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"\nreport written to {destination}")

    print()
    if total_tests == 0:
        print("VERDICT: RED -- no tests were discovered anywhere. Nothing was verified.")
        return 2
    if structural_problems:
        print(f"VERDICT: RED -- {len(structural_problems)} declared suite(s) missing or empty: "
              + ", ".join(g.name for g, _ in structural_problems))
        print(f"         {total_tests} test(s) ran from the suites that do exist; "
              "the missing suites would have to pass too.")
        if total_failures:
            # Both reasons are named: a missing suite must not hide the failing ones.
            print(f"         and {total_failures} failure(s)/error(s)/timeout(s) in: "
                  + ", ".join(g.name for g, results in rows
                              if any(r.status in ("FAIL", "ERROR", "TIMEOUT") for r in results)))
        return 2
    if empty_suites:
        print("VERDICT: RED -- suite(s) with no tests: "
              + ", ".join(g.name for g, _ in empty_suites))
        return 2
    if total_failures:
        print(f"VERDICT: RED -- {total_failures} failure(s)/error(s)/timeout(s) in {total_tests} "
              f"test(s) across {len(rows)} suites ({elapsed:.2f}s).")
        return 1

    print(f"VERDICT: GREEN -- {total_tests} test(s) passed in {len(rows)} suites "
          f"({total_skipped} skipped, {elapsed:.2f}s).")
    print("Evidence, not review: see README 'What green does and does not prove'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
