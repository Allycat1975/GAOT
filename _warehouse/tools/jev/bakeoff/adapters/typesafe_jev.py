"""TypeSafe JEV adapter — `typesafe/jev-1.14` over the OpenRouter alpha decision endpoint.

CREDENTIAL DISCIPLINE (the reason this file is careful)
------------------------------------------------------
The key is read from `OPENROUTER_API_KEY` in the process environment and nowhere else: not a
constructor argument, not a file, not a config default. It is never logged, never written to a
result row, never put in `repr`, and every error string — ours, the HTTP client's, or the server's
own message echoed back — passes through `Redactor` before it escapes this module. A server that
reflects the Authorization header into a 401 body is a real failure mode; `test_key_never_leaks`
pins it.

Without a key `preflight()` raises `ModelUnavailable` in microseconds with a message naming the
variable. The runner then aborts without writing a results file, rather than producing 83 rows
that all say 401.

THE REQUEST
-----------
One POST per case, no batching: batching would hide per-case latency, which is one of the columns
the bake-off is for. The body is the Jev `state` object verbatim plus ONE typed `Choice` question
whose options each carry criteria, because a choice without criteria is a popularity contest among
tool names. `build_request_body()` is a pure function so the exact body can be printed and diffed
without a key or a network.

    POST https://openrouter.ai/api/alpha/decisions
    Authorization: Bearer $OPENROUTER_API_KEY      (redacted in every error)
    {"model": "typesafe/jev-1.14",
     "state": {...},
     "questions": [{"id": "...", "type": "Choice", "prompt": "...",
                    "options": [{"id": "...", "label": "...", "criteria": [...]}],
                    "require_probabilities": true}],
     "answer_format": {"probabilities": "all_options", "choice": "option_id"}}

VERIFICATION STATUS: the endpoint, model id and body shape come from the harness spec for this
bake-off. They are UNVERIFIED against the live service because this environment has no key. Expect
the first real call to require a shape fix; `parse_response()` accepts the four response shapes the
spec and the public answer files use, so a mismatch is a small edit rather than a rewrite.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

try:  # package import
    from ..protocol import (
        KIND_PROBABILITY,
        ModelAnswer,
        ModelError,
        ModelUnavailable,
        coerce_answer,
    )
except ImportError:  # direct execution
    import sys
    from pathlib import Path as _Path

    for _parent in _Path(__file__).resolve().parents:
        if (_parent / "_warehouse" / "tools" / "jev" / "bakeoff" / "protocol.py").exists():
            sys.path.insert(0, str(_parent))
            break
    from _warehouse.tools.jev.bakeoff.protocol import (  # type: ignore[no-redef]
        KIND_PROBABILITY,
        ModelAnswer,
        ModelError,
        ModelUnavailable,
        coerce_answer,
    )

KEY_ENV = "OPENROUTER_API_KEY"
DEFAULT_BASE_URL = "https://openrouter.ai/api/alpha"
DEFAULT_MODEL = "typesafe/jev-1.14"
SYSTEMONE_BASE_URL = "https://api.typesafe.ai"
DECISIONS_PATH = "/decisions"
SYSTEMONE_PATH = "/v1/systemone"

#: Anything that looks like a bearer token or a vendor key. Belt and braces beside Redactor's
#: exact-value replacement, because a key can appear truncated or URL-encoded in an error body.
_TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{6,}"),
    re.compile(r"\bsk-[A-Za-z0-9._\-]{6,}"),
    re.compile(r"\b(sk|pk|or)-[A-Za-z0-9._\-]{12,}"),
)


class Redactor:
    """Removes the live key and anything token-shaped from a string, for logs and errors."""

    PLACEHOLDER = "[REDACTED]"

    def __init__(self, secrets: Sequence[str] = ()):
        # longest first, so a key that contains another secret is replaced whole
        self._secrets = sorted({s for s in secrets if s and len(s) >= 4}, key=len, reverse=True)

    def __call__(self, text: Any) -> str:
        out = str(text)
        for secret in self._secrets:
            out = out.replace(secret, self.PLACEHOLDER)
            # URL-encoded and JSON-escaped forms of the same value
            out = out.replace(urllib.parse.quote(secret, safe=""), self.PLACEHOLDER)
        for pattern in _TOKEN_PATTERNS:
            out = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + self.PLACEHOLDER, out)
        return out

    def mapping(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Redact every string in a nested structure. Used for stored raw responses."""
        def walk(value: Any) -> Any:
            if isinstance(value, str):
                return self(value)
            if isinstance(value, Mapping):
                return {k: walk(v) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [walk(v) for v in value]
            return value
        return walk(dict(payload))


def resolve_api_key(environ: Mapping[str, str] | None = None) -> str | None:
    """The ONLY place the key is read. Whitespace-stripped; empty is treated as absent."""
    env = os.environ if environ is None else environ
    value = (env.get(KEY_ENV) or "").strip()
    return value or None


def build_request_body(state: Mapping[str, Any], question: str, options: Sequence[str],
                       *, model: str = DEFAULT_MODEL, question_id: str = "q1",
                       criteria: Mapping[str, Sequence[str]] | None = None,
                       labels: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The exact body sent. Pure: no key, no clock, no network — so it can be printed and diffed.

    One typed `Choice` question. Each option carries `criteria`: the statements that would make it
    correct. When the caller supplies none, the default criterion is the question itself, stated
    per option rather than left implicit — an option with no criterion cannot be argued about after
    the fact.
    """
    criteria = criteria or {}
    labels = labels or {}
    built_options = []
    for index, option in enumerate(options):
        statements = list(criteria.get(option) or [])
        if not statements:
            statements = [f"Selecting this option correctly answers: {question}"]
        built_options.append({
            "id": option,
            "label": labels.get(option, option),
            "criteria": [
                {"id": f"{question_id}.opt{index}.{n}",
                 "statement": statement,
                 "weight": 1.0}
                for n, statement in enumerate(statements)
            ],
        })
    return {
        "model": model,
        "state": dict(state),
        "questions": [{
            "id": question_id,
            "type": "Choice",
            "prompt": question,
            "options": built_options,
            "require_probabilities": True,
            "single_answer": True,
        }],
        "answer_format": {"probabilities": "all_options", "choice": "option_id"},
    }


def _default_transport(url: str, body: dict[str, Any], headers: Mapping[str, str],
                       timeout_s: float) -> dict[str, Any]:
    """POST JSON, return the decoded body. Raises ModelError/ModelUnavailable with raw text.

    Kept as a module function so tests can inject a fake without monkeypatching urllib.
    """
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST",
                                     headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:  # carries a body that may echo the header
        body_text = ""
        try:
            body_text = exc.read().decode("utf-8", "replace")[:2000]
        except Exception:  # noqa: BLE001 - never mask the HTTP error with a read error
            pass
        raise HttpFailure(status=int(exc.code), body=body_text) from None
    except urllib.error.URLError as exc:
        raise TransportFailure(reason=str(exc.reason)) from None
    except TimeoutError:
        raise TransportFailure(reason=f"timed out after {timeout_s:.0f}s") from None


class HttpFailure(RuntimeError):
    def __init__(self, status: int, body: str):
        self.status = status
        self.body = body
        super().__init__(f"HTTP {status}: {body}")


class TransportFailure(RuntimeError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"transport failed: {reason}")


def parse_response(payload: Mapping[str, Any], *, options: Sequence[str], question_id: str,
                   model_id: str, latency_ms: float) -> ModelAnswer:
    """Accept the four shapes the spec and the public answer files use.

    1. {"answers": {"<qid>": {"choice": ..., "probabilities": {...}}}}
    2. {"answers": [{"id"/"question_id": ..., "choice": ..., "probabilities": {...}}]}
    3. {"choice": ..., "probabilities": {...}}                  (flat)
    4. {"probabilities": [p, p, ...]} parallel to `options`, choice = argmax
    """
    container: Mapping[str, Any] = payload
    answers = payload.get("answers")
    if isinstance(answers, Mapping):
        container = answers.get(question_id) or next(iter(answers.values()), {}) or {}
    elif isinstance(answers, list):
        picked = None
        for item in answers:
            if isinstance(item, Mapping) and item.get("id", item.get("question_id")) in (None, question_id):
                picked = item
                break
        container = picked or {}
    if not isinstance(container, Mapping):  # pragma: no cover - defensive
        raise ModelError(model_id, f"unparseable response container: {type(container).__name__}")

    probs_raw = container.get("probabilities")
    probabilities: dict[str, float] = {}
    if isinstance(probs_raw, Mapping):
        probabilities = {str(k): float(v) for k, v in probs_raw.items() if _is_number(v)}
    elif isinstance(probs_raw, list):
        probabilities = {option: float(value) for option, value in zip(options, probs_raw)
                         if _is_number(value)}

    choice = container.get("choice") or container.get("label") or container.get("answer")
    if not isinstance(choice, str) or not choice:
        if probabilities:
            choice = max(probabilities.items(), key=lambda kv: kv[1])[0]
        else:
            raise ModelError(model_id, "response contained neither a choice nor probabilities")

    confidence = container.get("confidence")
    if confidence is None and choice in probabilities:
        confidence = probabilities[choice]

    return coerce_answer({
        "probabilities": probabilities,
        "choice": choice,
        "confidence": confidence,
        "model_id": model_id,
        "latency_ms": latency_ms,
        "cost_usd": float(container.get("cost_usd") or payload.get("usage", {}).get("cost_usd") or 0.0),
        "confidence_kind": KIND_PROBABILITY if confidence is not None else "model_returned_no_probability",
        "basis": f"typesafe decision API ({container.get('model') or model_id})",
        "raw": container,
    }, options=options, model_id=model_id)


def _is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


@dataclass
class TypeSafeJevModel:
    """One TypeSafe decision-model endpoint. Construct without a key; it fails at preflight."""

    model_id: str = DEFAULT_MODEL
    kind: str = "jev"
    base_url: str = DEFAULT_BASE_URL
    path: str = DECISIONS_PATH
    timeout_s: float = 60.0
    transport: Callable[..., dict[str, Any]] | None = None
    #: never a secret: repr must be safe to paste into a bug report
    _key_env: str = field(default=KEY_ENV, repr=True)

    def __post_init__(self) -> None:
        self.base_url = (self.base_url or DEFAULT_BASE_URL).rstrip("/")
        self.path = self.path if self.path.startswith("/") else "/" + self.path
        if self.transport is None:
            self.transport = _default_transport
        self._redactor = Redactor([resolve_api_key() or ""])

    # ---------------------------------------------------------------- credentials
    def _require_key(self) -> str:
        key = resolve_api_key()
        if key is None:
            raise ModelUnavailable(
                self.model_id,
                f"{KEY_ENV} is not set in the environment, so no request can be authorised",
                remedy=(f"export {KEY_ENV}=<key> and re-run; the adapter reads the environment "
                        f"only and will not accept a key as an argument"),
                measurements={"env_var": KEY_ENV, "present": False,
                              "endpoint": self.url},
            )
        self._redactor = Redactor([key])
        return key

    @property
    def url(self) -> str:
        return f"{self.base_url}{self.path}"

    def preflight(self) -> dict[str, Any]:
        """Confirm a key exists. Deliberately does NOT spend a call to test the endpoint."""
        key = self._require_key()
        return {"model_id": self.model_id, "ready": True, "endpoint": self.url,
                "credential": f"{KEY_ENV} present ({len(key)} chars, value not retained)",
                "probe": "no call made: preflight must not spend money"}

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._require_key()}",
                "Accept": "application/json",
                "User-Agent": "jev-bakeoff/1.0"}

    # ---------------------------------------------------------------- scoring
    def score(self, state: dict, question: str, options: list[str]) -> dict:
        options = [str(o) for o in options]
        if not options:
            raise ModelError(self.model_id, "case has no options")
        key = self._require_key()  # raises ModelUnavailable before any network work
        body = build_request_body(state, question, options, model=self.model_id,
                                  criteria=state.get("criteria") if isinstance(state, dict) else None,
                                  labels=state.get("labels") if isinstance(state, dict) else None)
        headers = {"Authorization": f"Bearer {key}", "Accept": "application/json",
                   "User-Agent": "jev-bakeoff/1.0"}

        started = time.perf_counter()
        try:
            payload = self.transport(self.url, body, headers, self.timeout_s)
        except HttpFailure as exc:
            latency = (time.perf_counter() - started) * 1000.0
            message = self._redactor(f"HTTP {exc.status} from {self.url}: {exc.body}")
            if exc.status in (401, 403):
                raise ModelUnavailable(
                    self.model_id,
                    f"the endpoint rejected the credential ({message})",
                    remedy=f"check that {KEY_ENV} is a valid key for {self.url}",
                    measurements={"status": exc.status, "latency_ms": round(latency, 3)},
                ) from None
            if exc.status == 429:
                raise ModelError(self.model_id, f"rate limited: {message}") from None
            raise ModelError(self.model_id, message) from None
        except TransportFailure as exc:
            raise ModelError(self.model_id, self._redactor(str(exc))) from None
        except json.JSONDecodeError as exc:
            raise ModelError(self.model_id, f"response was not JSON: {exc}") from None
        except Exception as exc:  # noqa: BLE001 - anything else is still surfaced redacted
            raise ModelError(self.model_id, self._redactor(f"{type(exc).__name__}: {exc}")) from None

        latency = (time.perf_counter() - started) * 1000.0
        try:
            answer = parse_response(payload, options=options, question_id="q1",
                                    model_id=self.model_id, latency_ms=latency)
        except ModelError as exc:
            raise ModelError(self.model_id, self._redactor(str(exc))) from None
        except Exception as exc:  # noqa: BLE001
            raise ModelError(self.model_id, self._redactor(f"unparseable answer: {exc}")) from None

        return {
            **answer.to_dict(),
            "raw": self._redactor.mapping(answer.raw),
        }


def systemone_model(model_id: str = DEFAULT_MODEL, *, base_url: str = SYSTEMONE_BASE_URL,
                    timeout_s: float = 60.0,
                    transport: Callable[..., dict[str, Any]] | None = None) -> TypeSafeJevModel:
    """The `/v1/systemone` variant, same body, same credential discipline."""
    return TypeSafeJevModel(model_id=model_id, base_url=base_url, path=SYSTEMONE_PATH,
                            timeout_s=timeout_s, transport=transport)
