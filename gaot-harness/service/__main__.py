"""``python -m service`` — bind the surface to loopback.

The token is read from GAOT_HARNESS_TOKEN. No token, no server: a harness surface
without auth is a shell on the kernel.
"""

from __future__ import annotations

import sys

import uvicorn

from .app import create_app
from .config import Settings


def main(argv: list[str] | None = None) -> int:
    settings = Settings.from_env()
    if not settings.token:
        print(
            "REFUSED: GAOT_HARNESS_TOKEN is unset.\n"
            "         The service fails closed rather than serving unauthenticated.\n"
            "         Set it first, e.g.  export GAOT_HARNESS_TOKEN=$(python -c "
            "\"import secrets;print(secrets.token_urlsafe(32))\")",
            file=sys.stderr,
        )
        return 2

    if settings.host not in {"127.0.0.1", "localhost", "::1"}:
        print(
            f"WARNING: binding {settings.host}:{settings.port} is not loopback. "
            "The PRD default is 127.0.0.1.",
            file=sys.stderr,
        )

    if not settings.runner_path.is_file():
        print(f"WARNING: runner.py not found at {settings.runner_path}", file=sys.stderr)

    print(f"gaot-harness listening on http://{settings.host}:{settings.port}")
    print(f"  kernel : {settings.kernel_dir}")
    print(f"  state  : {settings.state_dir}")
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
