#!/usr/bin/env python3
"""
Hermes Genesis Engineer — minimal cloud runner (Phase 1, "option 2" interim path).

Sends a task to the configured model via the Ollama cloud OpenAI-compatible API,
prefixed with the Hermes persona (hermes_system_prompt.md). This is the interim
runner that gets Hermes usable today without depending on the local `ollama` install
or the `ollama launch claude` path.

SECRET HANDLING: the Ollama API key is read from OLLAMA_API_KEY for per-session
injection, then from the current user's Windows Credential Manager entry. It is never
hardcoded or stored in the repository. Model is set by HERMES_MODEL (default
deepseek-v4.1-flash) and the OpenAI-compatible endpoint by HERMES_ENDPOINT. When the
endpoint is not explicitly overridden, an installed approved local Ollama model is
preferred and the cloud endpoint remains the fallback, so scheduled runs can recover
from a blocked cloud socket without changing the RLM bridge.

Usage:
    python hermes_run.py --allow-legacy-inline-task "bounded smoke-test task"
    Use hermes_task.py with --context-file or --rlm-packet for governed work.
"""
import os
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

try:
    from .ollama_credential import load_ollama_api_key
except ImportError:  # direct script execution
    from ollama_credential import load_ollama_api_key

DEFAULT_ENDPOINT = "https://ollama.com/v1/chat/completions"
LOCAL_ENDPOINT = os.environ.get(
    "HERMES_LOCAL_ENDPOINT", "http://127.0.0.1:11434/v1/chat/completions"
)
ENDPOINT = os.environ.get("HERMES_ENDPOINT", DEFAULT_ENDPOINT)
DEFAULT_MODEL = "deepseek-v4.1-flash"
RETIRED_MODEL_ALIASES = {
    "deepseek-v4-flash": DEFAULT_MODEL,
    "deepseek-v4-flash:cloud": DEFAULT_MODEL,
}


def normalize_model_id(model: str | None) -> str:
    """Migrate retired Hermes aliases to the Guardian-approved worker ID."""
    requested = (model or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    return RETIRED_MODEL_ALIASES.get(requested, requested)


MODEL = normalize_model_id(os.environ.get("HERMES_MODEL"))
REASONING_EFFORT = os.environ.get("HERMES_REASONING_EFFORT", "none")
KEY = load_ollama_api_key()
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROMPT_PATH = os.path.join(_HERE, "hermes_system_prompt.md")
LAST_CALL_RECEIPT = None


def _endpoint_requires_key(endpoint: str | None = None) -> bool:
    """Cloud endpoints require credentials; an explicit loopback endpoint may be keyless."""
    host = (urlparse(endpoint or ENDPOINT).hostname or "").lower()
    return host not in {"localhost", "127.0.0.1", "::1"}


def _local_model_name(model: str | None = None) -> str:
    """Map the logical approved model name to Ollama's installed cloud-model tag."""
    resolved = model or MODEL
    return resolved if ":" in resolved else f"{resolved}:cloud"


def _local_backend_available(model: str | None = None) -> bool:
    """Check only the local Ollama model catalogue; never send workspace content."""
    target = _local_model_name(model or MODEL)
    base = LOCAL_ENDPOINT.split("/v1/", 1)[0].rstrip("/")
    request = urllib.request.Request(f"{base}/api/tags")
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            body = json.load(response)
        names = {str(item.get("name", "")) for item in body.get("models", [])}
        return target in names
    except Exception:  # noqa: BLE001
        return False


def _backend_candidates() -> list[tuple[str, str]]:
    """Return explicit endpoint first; otherwise prefer an installed local approved model."""
    if ENDPOINT != DEFAULT_ENDPOINT:
        return [(ENDPOINT, MODEL)]
    local_model = _local_model_name(MODEL)
    if _local_backend_available(local_model):
        return [(LOCAL_ENDPOINT, local_model), (ENDPOINT, MODEL)]
    return [(ENDPOINT, MODEL)]


def _model_locus(model: str) -> dict:
    """Where the model is actually served, as the local Ollama daemon reports it.

    `mode` used to mean `not _endpoint_requires_key(endpoint)` - i.e. "the socket I dialled is
    on loopback". That is a fact about the TRANSPORT, and it was being written into a field
    named `mode` in a receipt that read `mode: local` while Ollama itself reported
    `remote_host: https://ollama.com` for the same model. Loopback to a daemon that proxies to
    a cloud host is not local inference, and a receipt that says "local" for it is wrong.

    The daemon knows, and the kernel already asks it: `/api/tags` (the catalogue call behind
    `_local_backend_available`) lists every model with `remote_host` and `remote_model` when
    the daemon proxies it. So the answer is available without sending any workspace content -
    only a model name is looked at.

    Returns ``{"remote_host": ..., "remote_model": ...}``; empty values mean the daemon did
    not report a remote host (served locally, or the catalogue could not be read).
    """
    target = _local_model_name(model)
    base = LOCAL_ENDPOINT.split("/v1/", 1)[0].rstrip("/")
    try:
        request = urllib.request.Request(f"{base}/api/tags")
        with urllib.request.urlopen(request, timeout=2) as response:
            body = json.load(response)
    except Exception:  # noqa: BLE001 - no catalogue means "not reported", never "local"
        return {"remote_host": "", "remote_model": "", "catalogue": "unreadable"}
    for item in body.get("models", []):
        if str(item.get("name", "")) == target:
            return {"remote_host": str(item.get("remote_host") or ""),
                    "remote_model": str(item.get("remote_model") or ""),
                    "catalogue": "read"}
    return {"remote_host": "", "remote_model": "", "catalogue": "model_not_listed"}


def _run_backend(task: str, endpoint: str, model: str, max_tokens: int) -> str:
    global LAST_CALL_RECEIPT
    # `transport` is what can be observed at this layer: which socket was dialled.
    transport = "local" if not _endpoint_requires_key(endpoint) else "cloud"
    locus = _model_locus(model) if transport == "local" else {
        "remote_host": DEFAULT_ENDPOINT, "remote_model": "", "catalogue": "not_applicable"}
    # `mode` is the honest composite. "local" now means local inference, not merely a
    # loopback address: a local daemon proxying the model to a cloud host is `local_proxy`.
    if transport == "cloud":
        mode = "cloud"
    elif locus.get("remote_host"):
        mode = "local_proxy"
    elif locus.get("catalogue") == "read":
        mode = "local"
    else:
        # The catalogue could not be read, so "served locally" is UNVERIFIED. Say so rather
        # than inferring local inference from a loopback socket.
        mode = "local_unverified"
    receipt = {
        "provider": "ollama",
        "endpoint_host": (urlparse(endpoint).hostname or ""),
        "model_requested": model,
        "mode": mode,
        "transport": transport,
        "remote_host": locus.get("remote_host") or None,
        "remote_model": locus.get("remote_model") or None,
        "mode_source": "ollama /api/tags remote_host" if locus.get("catalogue") == "read"
                       else f"ollama catalogue {locus.get('catalogue') or 'not queried'}",
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "failed",
    }
    if not KEY and _endpoint_requires_key(endpoint):
        receipt["error"] = "missing_credentials"
        LAST_CALL_RECEIPT = receipt
        raise RuntimeError("No Ollama key is available in the process or Windows Credential Manager.")
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": Path(_PROMPT_PATH).read_text(encoding="utf-8")},
            {"role": "user", "content": task},
        ],
        "stream": False,
        "max_tokens": max_tokens,
        # DeepSeek reasoning models can otherwise consume the entire completion
        # allowance before emitting final content. Hermes needs a reviewable
        # worker artefact, not a reasoning-only response.
        "reasoning_effort": REASONING_EFFORT,
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if KEY:
        headers["Authorization"] = f"Bearer {KEY}"
    req = urllib.request.Request(endpoint, data=payload, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=150) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        receipt["error"] = f"HTTP {e.code}: {body[:300]}"
        LAST_CALL_RECEIPT = receipt
        raise RuntimeError(f"Hermes backend ({model}) HTTP {e.code}: {body[:300]}")
    except Exception as e:  # noqa: BLE001
        receipt["error"] = str(e)[:300]
        LAST_CALL_RECEIPT = receipt
        raise RuntimeError(f"calling Hermes backend ({model}): {e}")
    choice = data["choices"][0]
    msg = choice["message"]
    content = msg.get("content") or "(no content returned)"
    if not content.strip() or content.strip() == "(no content returned)":
        receipt["error"] = "empty_content"
        receipt["finish_reason"] = choice.get("finish_reason")
        receipt["reasoning_effort"] = REASONING_EFFORT
        if isinstance(data.get("usage"), dict):
            receipt["usage"] = data["usage"]
        LAST_CALL_RECEIPT = receipt
        raise RuntimeError(
            f"Hermes backend ({model}) returned empty content "
            f"(finish_reason={choice.get('finish_reason')!r}, usage={data.get('usage')!r})"
        )
    receipt.update({"status": "success", "model_used": model,
                    "reasoning_effort": REASONING_EFFORT,
                    "finish_reason": choice.get("finish_reason"),
                    "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    if isinstance(data.get("usage"), dict):
        receipt["usage"] = data["usage"]
    LAST_CALL_RECEIPT = receipt
    return content


def run_hermes(task, max_tokens=4000):
    """Send one task to the Hermes backend and return (content, model).

    Reusable entry point so other tools (e.g. the harvest hook `hermes_task.py`)
    can call Hermes without shelling out. Raises RuntimeError on failure.
    """
    failures: list[str] = []
    for endpoint, model in _backend_candidates():
        try:
            return _run_backend(task, endpoint, model, max_tokens), model
        except RuntimeError as exc:
            failures.append(str(exc))
    raise RuntimeError("; ".join(failures) or "no Hermes backend candidate available")


def last_call_receipt() -> dict:
    """Return a copy of the last provider receipt, excluding credentials and prompt content."""
    return dict(LAST_CALL_RECEIPT or {"status": "unknown", "provider": "ollama"})


def build_rlm_model_task(task, root, packet, requested_variables, *, max_total_chars=20_000):
    """Build a bounded RLM request without interpolating the workspace context wholesale."""
    import sys

    root_path = Path(root).resolve()
    project_root = str(root_path)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from _warehouse.tools.system_health.rlm_control import build_rlm_request

    request = build_rlm_request(
        root_path, packet, task, list(requested_variables), max_total_chars=max_total_chars
    )
    return json.dumps(request, ensure_ascii=False, sort_keys=True)


def run_hermes_rlm(task, root, packet, requested_variables, max_tokens=4000, *, max_total_chars=20_000):
    """Run Hermes with explicitly requested, bounded context variables only."""
    return run_hermes(
        build_rlm_model_task(
            task, root, packet, requested_variables, max_total_chars=max_total_chars
        ),
        max_tokens=max_tokens,
    )


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Run an explicit Hermes smoke task")
    parser.add_argument("--allow-legacy-inline-task", action="store_true",
                        help="explicitly permit a bounded inline smoke test; governed work must use RLM")
    parser.add_argument("task", nargs="*", help="task text (or pipe via stdin for the explicit smoke test)")
    args = parser.parse_args()
    if not args.allow_legacy_inline_task:
        sys.exit("ERROR: raw Hermes CLI use is disabled by default; use hermes_task.py with --context-file or --rlm-packet")
    task = " ".join(args.task).strip()
    if not task and not sys.stdin.isatty():
        task = sys.stdin.read().strip()
    if not task:
        sys.exit('No task provided. Usage: python hermes_run.py "<task>"')
    try:
        content, model = run_hermes(task)
    except RuntimeError as e:
        sys.exit(f"ERROR: {e}")
    sys.stdout.write(f"--- Hermes Genesis Engineer ({model}) ---\n{content}\n")


if __name__ == "__main__":
    main()
