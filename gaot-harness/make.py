#!/usr/bin/env python
"""GAOT harness dev loop -- the documented entry point.

`make` is not installed on every supported host (the Windows/git-bash box this repo is
developed on has none), so this module *is* the interface. The Makefile next to it is a
thin shim for hosts that do have make; both run the same code, so the two cannot drift.

    python make.py verify     # everything: all harness suites + the kernel checks
    python make.py test       # fast: this directory's suites + kernel checks
    python make.py run        # serve on 127.0.0.1:3210
    python make.py health     # GET /v1/health
    python make.py clean      # drop caches and harness-local run artifacts

Environment:
    GAOT_HOST   bind address for `run`/`health` (default 127.0.0.1)
    GAOT_PORT   port for `run`/`health` (default 3210)
    PYTHON      interpreter for the Makefile shim (default `python`)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HARNESS_ROOT = Path(__file__).resolve().parent
REPO_ROOT = HARNESS_ROOT.parent
RUN_ALL = HARNESS_ROOT / "tests" / "run_all.py"

HOST = os.environ.get("GAOT_HOST", "127.0.0.1")
PORT = os.environ.get("GAOT_PORT", "3210")

SERVICE_DIR = HARNESS_ROOT / "service"
SCAN_SKIP = {"__pycache__", ".venv", "venv", "node_modules", "__init__.py"}


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    parts = [str(HARNESS_ROOT), str(REPO_ROOT)]
    if env.get("PYTHONPATH"):
        parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(parts)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return env


# --------------------------------------------------------------------------- verify / test

def cmd_verify() -> int:
    """Run every declared suite. Non-zero if anything fails or a declared suite is absent."""
    proc = subprocess.run([sys.executable, str(RUN_ALL)], cwd=str(HARNESS_ROOT), env=_child_env())
    return proc.returncode


def cmd_test() -> int:
    """Fast loop: the harness's own suites and the kernel interface checks.

    Not the gate -- `verify` is. This target exists so a contributor editing the runner
    or the docs does not have to wait on the service/adapter/contract suites.
    """
    proc = subprocess.run(
        [sys.executable, str(RUN_ALL), "--only", "harness,kernel"],
        cwd=str(HARNESS_ROOT), env=_child_env())
    return proc.returncode


# --------------------------------------------------------------------------- run

def find_service_app() -> tuple[str | None, str]:
    """Locate the FastAPI app to serve, or explain why it cannot be found.

    Returns ("service.app:app", "") on success, (None, reason) otherwise.
    """
    if not SERVICE_DIR.is_dir():
        return None, (f"{SERVICE_DIR} does not exist yet -- W1 owns it. "
                      "`run` refuses rather than serving nothing.")

    candidates: list[Path] = []
    for path in sorted(SERVICE_DIR.rglob("*.py")):
        if any(part in SCAN_SKIP for part in path.relative_to(SERVICE_DIR).parts):
            continue
        candidates.append(path)

    for path in candidates:
        try:
            source = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "FastAPI(" not in source:
            continue
        if "app = FastAPI(" not in source and "app=FastAPI(" not in source:
            return None, (f"{path.relative_to(HARNESS_ROOT)} builds a FastAPI object but does not "
                          "assign it to a module-level `app`; uvicorn needs `module:app`. "
                          "Add `app = create_app()` or run it the way its README says.")
        module = ".".join(path.relative_to(HARNESS_ROOT).with_suffix("").parts)
        return f"{module}:app", ""

    return None, (f"no module under {SERVICE_DIR} assigns a FastAPI app "
                  f"({len(candidates)} .py file(s) scanned). W1 owns the service surface.")


def cmd_run() -> int:
    target, reason = find_service_app()
    if target is None:
        print(f"cannot start the service: {reason}", file=sys.stderr)
        return 1

    url = f"http://{HOST}:{PORT}"
    print(f"starting GAOT harness service: {target}")
    print(f"  bind   {url}")
    print(f"  health {url}/v1/health")
    print("  token  bearer service token is required by the app; set it in the service env")
    print("  stop   Ctrl-C")
    print()

    proc = subprocess.run(
        [sys.executable, "-m", "uvicorn", target, "--host", HOST, "--port", str(PORT)],
        cwd=str(HARNESS_ROOT), env=_child_env())
    return proc.returncode


# --------------------------------------------------------------------------- health

def _auth_headers() -> list[str]:
    """Forward the service token as a header when it is in the environment.

    Never printed: `health` reports the status code and the body, not the credential.
    """
    token = os.environ.get("GAOT_HARNESS_TOKEN")
    return ["-H", f"Authorization: Bearer {token}"] if token else []


def _curl(url: str) -> tuple[int, str] | None:
    curl = shutil.which("curl")
    if not curl:
        return None

    fd, body_path = tempfile.mkstemp(prefix="gaot-health-", suffix=".json")
    os.close(fd)
    try:
        cmd = [curl, "-sS", "--max-time", "5", "-H", "Accept: application/json",
               *_auth_headers(), "-o", body_path, "-w", "%{http_code}", url]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        raw_code = (proc.stdout or "").strip()
        try:
            code = int(raw_code)
        except ValueError:
            code = 0
        with open(body_path, encoding="utf-8", errors="replace") as handle:
            body = handle.read()
        if proc.returncode != 0 and not body:
            # Transport failure: curl's own message is the most useful text.
            body = (proc.stderr or "").strip()
            code = 0
        return code, body
    finally:
        Path(body_path).unlink(missing_ok=True)


def _urllib(url: str) -> tuple[int, str]:
    headers = {"Accept": "application/json"}
    token = os.environ.get("GAOT_HARNESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except urllib.error.URLError as exc:
        return 0, f"connection failed: {exc.reason}"


def cmd_health() -> int:
    url = f"http://{HOST}:{PORT}/v1/health"
    print(f"GET {url}")
    result = _curl(url)
    if result is None:
        print("  (curl not found; falling back to urllib)")
        result = _urllib(url)
    code, body = result
    print(f"  HTTP {code if code else 'no response'}")
    if body.strip():
        print("  " + body.strip().replace("\n", "\n  "))

    if code == 0:
        print("\nservice is not reachable. Start it with:  python make.py run", file=sys.stderr)
        return 1
    if code == 401:
        print("\nservice is up but refused the request: it is fail-closed without a valid "
              "bearer token. Set GAOT_HARNESS_TOKEN in the environment (the same value the "
              "service was started with) and retry.", file=sys.stderr)
        return 1
    if code != 200:
        return 1
    return 0


# --------------------------------------------------------------------------- clean

def cmd_clean() -> int:
    """Remove caches and harness-local run artifacts.

    Never touches `_warehouse/tools/gaot1/runs/`: those directories are run evidence and
    the PRD's whole argument is that evidence is not disposable.
    """
    removed: dict[str, int] = {}

    for cache in HARNESS_ROOT.rglob("__pycache__"):
        if cache.is_dir():
            shutil.rmtree(cache, ignore_errors=True)
            removed["__pycache__"] = removed.get("__pycache__", 0) + 1

    for pattern in ("*.pyc", "*.pyo"):
        for stale in HARNESS_ROOT.rglob(pattern):
            stale.unlink(missing_ok=True)
            removed[pattern] = removed.get(pattern, 0) + 1

    for name in (".pytest_cache", ".mypy_cache", ".ruff_cache", ".runtime", ".runs", "runs"):
        target = HARNESS_ROOT / name
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            removed[name] = removed.get(name, 0) + 1
        elif target.is_file():
            target.unlink(missing_ok=True)
            removed[name] = removed.get(name, 0) + 1

    if not removed:
        print("clean: nothing to remove")
    else:
        print("clean: removed " + ", ".join(f"{count} {name}" for name, count in sorted(removed.items())))
    print("clean: left _warehouse/tools/gaot1/runs/ untouched (run evidence)")
    return 0


# --------------------------------------------------------------------------- dispatch

TARGETS = {
    "verify": ("run every declared suite; non-zero on failure or a missing suite", cmd_verify),
    "test": ("fast: harness suites + kernel interface checks", cmd_test),
    "run": (f"serve the harness on {HOST}:{PORT}", cmd_run),
    "health": ("GET /v1/health on the running service", cmd_health),
    "clean": ("remove caches and harness-local run artifacts", cmd_clean),
}


def usage() -> None:
    print(__doc__.strip().splitlines()[0])
    print("\ntargets:")
    for name, (description, _) in TARGETS.items():
        print(f"  {name:<8} {description}")
    print("\nexit codes for verify: 0 green | 1 a suite failed | 2 a declared suite is missing or empty")


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] in ("-h", "--help", "help"):
        usage()
        return 0 if len(argv) == 2 else 2
    command = argv[1]
    if command not in TARGETS:
        print(f"unknown target: {command}", file=sys.stderr)
        usage()
        return 2
    started = time.perf_counter()
    code = TARGETS[command][1]()
    if command in ("verify", "test"):
        print(f"\n[{command}] exit {code} in {time.perf_counter() - started:.2f}s")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
