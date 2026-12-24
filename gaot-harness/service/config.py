"""Runtime configuration for the harness surface.

Everything is environment-driven so the same code runs under uvicorn, under
``python -m service``, and under the test suite (which injects a Settings
instance instead of touching the process environment).

Failure posture: the service token has no default. If ``GAOT_HARNESS_TOKEN``
is unset the app answers 503 on every route rather than running unwrapped.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parent          # gaot-harness/service
HARNESS_ROOT = SERVICE_ROOT.parent                     # gaot-harness
REPO_ROOT = HARNESS_ROOT.parent                        # genesis_holdings

DEFAULT_KERNEL_DIR = REPO_ROOT / "_warehouse" / "tools" / "gaot1"
DEFAULT_STATE_DIR = HARNESS_ROOT / "var"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser() if raw else default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class Settings:
    """Resolved paths and limits for one service instance."""

    # --- identity / bind -------------------------------------------------
    token: str | None = None
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT

    # --- kernel ----------------------------------------------------------
    kernel_dir: Path = field(default_factory=lambda: DEFAULT_KERNEL_DIR)
    python: str = field(default_factory=lambda: sys.executable)

    # --- service-owned state (never inside the kernel's runs/ tree) ------
    state_dir: Path = field(default_factory=lambda: DEFAULT_STATE_DIR)

    # --- admission -------------------------------------------------------
    # A confirmed-WorkUnit registry is the W2 seam. Without a file here, no
    # non-dry run is admitted, because the harness may not mint work.
    confirmed_workunits_path: Path | None = None
    # String manifests must resolve inside this root.
    manifest_root: Path = field(default_factory=lambda: REPO_ROOT)

    # --- escalation (PRD §5 rule 5) --------------------------------------
    # The kernel's own default is 1800 s of *in-process* blocking, inside the process
    # that would have to serve the answer. The service must never grant that: 0 parks
    # the unit at once, and "awaiting an answer" becomes a state instead of a hung
    # request. A caller may ask for a longer wait, up to max_escalation_wait_s, but
    # never up to the kernel's default.
    escalation_wait_s: int = 0
    max_escalation_wait_s: int = 60
    # How long POST /v1/runs may watch for an immediate escalation before answering
    # with a state. Bounded and small on purpose; never the kernel's escalation wait.
    await_state_s: float = 5.0
    max_await_state_s: float = 60.0

    # --- operational limits ---------------------------------------------
    probe_timeout_s: int = 120          # audit / cost-meter subprocesses
    max_manifest_bytes: int = 2_000_000

    @classmethod
    def from_env(cls) -> "Settings":
        # GAOT_HOST/GAOT_PORT are the W8 make.py bind knobs; honour them so `make run`
        # and the app agree on where the surface actually listens.
        host = os.environ.get("GAOT_HARNESS_HOST") or os.environ.get("GAOT_HOST") or DEFAULT_HOST
        port = _env_int(
            "GAOT_HARNESS_PORT",
            _env_int("GAOT_PORT", DEFAULT_PORT) if os.environ.get("GAOT_PORT") else DEFAULT_PORT,
        )
        return cls(
            token=os.environ.get("GAOT_HARNESS_TOKEN") or None,
            host=host,
            port=port,
            kernel_dir=_env_path("GAOT_KERNEL_DIR", DEFAULT_KERNEL_DIR),
            python=os.environ.get("GAOT_HARNESS_PYTHON") or sys.executable,
            state_dir=_env_path("GAOT_HARNESS_STATE_DIR", DEFAULT_STATE_DIR),
            confirmed_workunits_path=(
                _env_path("GAOT_HARNESS_CONFIRMED_WORKUNITS", Path())
                if os.environ.get("GAOT_HARNESS_CONFIRMED_WORKUNITS")
                else None
            ),
            manifest_root=_env_path("GAOT_HARNESS_MANIFEST_ROOT", REPO_ROOT),
            escalation_wait_s=_env_int("GAOT_HARNESS_ESCALATION_WAIT", 0),
            max_escalation_wait_s=_env_int("GAOT_HARNESS_MAX_ESCALATION_WAIT", 60),
            await_state_s=_env_float("GAOT_HARNESS_AWAIT_STATE", 5.0),
            max_await_state_s=_env_float("GAOT_HARNESS_MAX_AWAIT_STATE", 60.0),
        )

    # --- derived ---------------------------------------------------------
    @property
    def repo_root(self) -> Path:
        return REPO_ROOT

    @property
    def runs_dir(self) -> Path:
        return self.kernel_dir / "runs"

    @property
    def inbox_root(self) -> Path:
        return self.kernel_dir / "inbox"

    @property
    def runner_path(self) -> Path:
        return self.kernel_dir / "runner.py"

    @property
    def inbox_cli(self) -> Path:
        return self.kernel_dir / "inbox.py"

    @property
    def verifier_path(self) -> Path:
        return HARNESS_ROOT / "contract" / "verify_run_v2.py"

    @property
    def audit_tool(self) -> Path:
        return REPO_ROOT / "_warehouse" / "tools" / "role_harness_audit.py"

    @property
    def cost_meter(self) -> Path:
        return REPO_ROOT / "_warehouse" / "tools" / "cost_meter" / "cost_meter.py"

    @property
    def jobs_dir(self) -> Path:
        return self.state_dir / "runs"

    @property
    def logs_dir(self) -> Path:
        return self.state_dir / "logs"

    @property
    def locks_dir(self) -> Path:
        """Advisory per-run lock files (PRD §5 rule 4)."""
        return self.state_dir / "locks"

    @property
    def idempotency_path(self) -> Path:
        """key → runId registry (PRD §5 rule 3); survives a restart."""
        return self.state_dir / "idempotency_keys.json"

    def ensure_dirs(self) -> None:
        for path in (self.state_dir, self.jobs_dir, self.logs_dir, self.locks_dir):
            path.mkdir(parents=True, exist_ok=True)

    def public(self) -> dict:
        """Non-secret view, for /v1/health."""
        return {
            "kernelDir": str(self.kernel_dir),
            "runsDir": str(self.runs_dir),
            "stateDir": str(self.state_dir),
            "bind": f"{self.host}:{self.port}",
        }
