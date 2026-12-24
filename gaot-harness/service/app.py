"""GAOT harness service surface — PRD §5.

Eight endpoints, one direction of authority: this app reads kernel artefacts and
starts the kernel's own CLI. It never imports the kernel, never edits a run, and
never mutates canonical state.

Every JSON response carries ``runId`` (null where a response is not about one run).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import SERVICE_NAME, __version__
from . import admission, escalations, idempotency, kernel, lifecycle, runlock
from .config import Settings
from .runs import (
    LedgerView,
    project_run,
    project_unit,
    redact_entries,
    resume_eligibility,
    run_status,
    valid_run_id,
    valid_unit_id,
)

IDEMPOTENCY_HEADER = "Idempotency-Key"
IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/+=-]{0,199}$")

MISSING_KEY_DETAIL = (
    "POST /v1/runs requires an Idempotency-Key header. Without one a retry cannot be "
    "told apart from a second run, and two submissions in the same second collide on "
    "one run directory — the second run overwrites manifest.json and rationale.log "
    "and both runs' entries land in one chain-valid ledger (PRD §5 rule 3)."
)


class ServiceRefusal(Exception):
    """Raised by a dependency; answered with the same flat body shape as any route."""

    def __init__(self, status: int, code: str, detail: str, headers: dict | None = None,
                 run_id: str | None = None, **extra: Any):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.headers = headers or {}
        self.run_id = run_id
        self.extra = extra


# --------------------------------------------------------------------------- models


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest: dict | str | None = Field(
        default=None,
        description="Manifest object, or a path that resolves inside the manifest root.",
    )
    workUnitIds: list[str] | None = Field(
        default=None, description="Ids of confirmed WorkUnits to claim from the registry."
    )
    dryRun: bool = False
    runId: str | None = Field(default=None, description="Optional caller-supplied run id.")
    unitTimeout: int | None = None
    runTimeout: int | None = None
    escalationWait: int | None = None
    awaitState: float | None = Field(
        default=None,
        ge=0,
        description="Seconds POST /v1/runs may watch for an immediate escalation before "
                    "answering with a state. Bounded by the service (max 60 s); it is not "
                    "the kernel's --escalation-wait and never becomes one.",
    )


class ResumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest: dict | None = Field(
        default=None,
        description="Optional manifest; if supplied its fingerprint must match run/start.",
    )
    dryRun: bool | None = Field(
        default=None,
        description="Posture for the resumed dispatch. Needed only when the service has "
                    "no job record for the run (a run started by hand or by another process).",
    )


class AnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1)
    answeredBy: str | None = None
    rationale: str | None = None


# --------------------------------------------------------------------------- helpers


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def new_run_id() -> str:
    return f"HTTP-{utc_stamp()}-{secrets.token_hex(3)}"


def fail(status: int, code: str, detail: str, run_id: str | None = None, **extra) -> JSONResponse:
    body: dict[str, Any] = {"runId": run_id, "error": code, "detail": detail}
    body.update(extra)
    return JSONResponse(status_code=status, content=body)


def valid_idempotency_key(value: str) -> bool:
    return bool(value) and IDEMPOTENCY_KEY_RE.match(value) is not None


def request_fingerprint(body: RunRequest) -> str:
    """Identify the submission, not the key.

    A key is a promise the caller makes about *one* request. The same key with a
    different body is a different question and must not be answered with the old
    run, so the fingerprint covers the whole body, canonicalised.
    """
    payload = json.dumps(body.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def replay_response(settings: Settings, entry: dict) -> dict:
    """Answer a repeated key with the run it already started — never a new one."""
    body = dict(entry.get("response") or {})
    body["runId"] = entry.get("runId")
    body["idempotent_replay"] = True
    job = kernel.job_status(settings, entry.get("runId") or "")
    if job:
        body["status"] = job.get("status") or body.get("status")
        body["job"] = {
            "pid": job.get("pid"),
            "returnCode": job.get("returnCode"),
            "logPath": job.get("logPath"),
            "error": job.get("error"),
        }
    if entry.get("runId"):
        # An escalation is a state, so a replay must report the state *now*, not the one
        # captured when the key was first used.
        state = lifecycle.run_state(settings, entry["runId"])
        body.update({
            "state": state["state"],
            "escalationId": (state["pendingEscalationIds"][0]
                             if state["pendingEscalationIds"] else None),
            "escalationIds": state["pendingEscalationIds"],
            "escalations": state["escalations"],
            "resume": state["resume"],
            "nextAction": state["nextAction"],
        })
    return body


def claim_run(settings: Settings) -> tuple[str, Any, Any]:
    """Claim a fresh run id, its directory and its lock — in that order of atomicity.

    ``mkdir(exist_ok=False)`` decides the id (see ``kernel.claim_run_dir``); the lock
    then makes "one dispatch per run directory" true for the life of the run. A
    supplied id is locked before the directory is inspected, so a concurrent start
    is answered ``409 run_in_progress`` rather than ``run_id_exists`` — the caller
    needs to know a run is live, not that a directory happens to exist.
    """
    run_id = new_run_id()
    for _attempt in range(4):
        run_id, path = kernel.claim_run_dir(settings, run_id, suffix_on_collision=True)
        lock = runlock.RunLock(settings, run_id)
        try:
            lock.acquire()
        except runlock.RunInProgress:
            # Another dispatch owns this exact id: drop our empty claim, try again.
            kernel.discard_run_dir(path)
            run_id = new_run_id()
            continue
        return run_id, path, lock
    raise runlock.RunInProgress(run_id)


def claim_supplied_run(settings: Settings, run_id: str) -> tuple[str, Any, Any]:
    """A caller-chosen id is never suffixed and never reused: 409 if it is taken."""
    lock = runlock.RunLock(settings, run_id)
    try:
        lock.acquire()
    except runlock.RunInProgress as exc:
        raise ServiceRefusal(
            409, "run_in_progress",
            f"run {run_id!r} is already being dispatched; a second start against the same "
            "run directory would overwrite its manifest and rationale (PRD §5 rule 4)",
            run_id=run_id, holder=exc.holder,
        ) from exc
    try:
        if (settings.runs_dir / run_id).exists() or (settings.jobs_dir / run_id).exists():
            raise kernel.RunDirUnavailable(run_id, settings.runs_dir / run_id)
        run_id, path = kernel.claim_run_dir(settings, run_id, suffix_on_collision=False)
    except kernel.RunDirUnavailable as exc:
        lock.release()
        raise ServiceRefusal(
            409, "run_id_exists", f"run id {run_id!r} is already in use", run_id=run_id,
        ) from exc
    except BaseException:
        lock.release()
        raise
    return run_id, path, lock



def resolve_escalation_wait(settings: Settings, requested: int | None) -> tuple[int | None, dict]:
    """Decide the ``--escalation-wait`` the kernel child is given (PRD §5 rule 5).

    The kernel blocks in-process for this long, waiting on an answer only this service
    can serve. Granting its 1800 s default turns an escalation into a self-deadlock (one
    worker) or a half-hour hung request (many). The service parks the unit at once (0) and
    models "awaiting an answer" as a state; a caller may ask for a longer park, up to
    ``max_escalation_wait_s``.
    """
    ceiling = settings.max_escalation_wait_s
    if requested is None:
        effective = int(settings.escalation_wait_s)
        return effective, {"requested": None, "effective": effective, "ceiling": ceiling,
                           "parkedImmediately": effective == 0}
    if requested < 0 or requested > ceiling:
        return None, {
            "requested": requested,
            "ceiling": ceiling,
            "reason": (f"escalationWait must be between 0 and {ceiling}s. The kernel "
                       "blocks in-process for that long on an answer only this service "
                       "can serve, which is the self-deadlock PRD §5 rule 5 removes."),
        }
    effective = int(requested)
    return effective, {"requested": requested, "effective": effective, "ceiling": ceiling,
                       "parkedImmediately": effective == 0}


def observe_window(settings: Settings, requested: float | None, dry_run: bool) -> float:
    """How long ``POST /v1/runs`` may watch for an immediate escalation.

    Bounded and small, and unrelated to the kernel's escalation wait. A dry run cannot
    escalate (the kernel's escalation branch requires a real dispatch), so it is never
    watched.
    """
    if requested is None:
        return 0.0 if dry_run else float(settings.await_state_s)
    return max(0.0, min(float(requested), float(settings.max_await_state_s)))


def with_lifecycle(settings: Settings, run_id: str, payload: dict) -> dict:
    """Attach the lifecycle projection to a run view. Additive: ``status`` is untouched."""
    state = lifecycle.run_state(settings, run_id)
    payload.update({
        "state": state["state"],
        "runEndPresent": state["runEndPresent"],
        "escalations": state["escalations"],
        "pendingEscalationIds": state["pendingEscalationIds"],
        "resume": state["resume"],
        "nextAction": state["nextAction"],
        "transitionsFrom": state["transitionsFrom"],
    })
    return payload


def credential_bytes(value: str) -> bytes:
    """The bytes the client actually put on the wire, recovered losslessly.

    HTTP header values arrive as a latin-1 decoding of the raw bytes, so a token sent
    as UTF-8 comes back as mojibake — reversible exactly, because every code point is
    ≤ U+00FF. Comparing the strings instead is what raised ``TypeError`` on non-ASCII.
    """
    try:
        return value.encode("latin-1")
    except UnicodeEncodeError:
        # A value that never round-tripped through latin-1: still a credential, still
        # compared, just as UTF-8. It cannot match a token encoded the other way.
        return value.encode("utf-8", "surrogatepass")


def require_token(request: Request) -> None:
    """Bearer auth, fail-closed when the token itself is not configured.

    Compared as bytes: ``hmac.compare_digest`` raises ``TypeError`` on a ``str`` that
    holds non-ASCII, so a caller who sent ``Authorization: Bearer <non-ascii>`` got a
    plain-text 500 instead of a 401. A malformed credential is an auth failure, never a
    server error — and an error path that depends on the *attacker's* input is worse
    than either.
    """
    settings: Settings = request.app.state.settings
    if not settings.token:
        raise ServiceRefusal(
            503,
            "service_token_not_configured",
            "GAOT_HARNESS_TOKEN is unset; the service refuses to serve without a token",
        )
    header = request.headers.get("authorization") or ""
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer":
        raise ServiceRefusal(
            401,
            "unauthorized",
            "missing or invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        presented = credential_bytes(value.strip())
        expected = settings.token.encode("utf-8", "surrogatepass")
    except (UnicodeEncodeError, AttributeError):
        presented, expected = b"", b"\x00"     # unrepresentable ⇒ cannot match
    if not hmac.compare_digest(presented, expected):
        raise ServiceRefusal(
            401,
            "unauthorized",
            "missing or invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def kernel_identity(settings: Settings) -> dict:
    runner = settings.runner_path
    identity = {"path": str(runner), "present": runner.is_file()}
    if runner.is_file():
        data = runner.read_bytes()
        identity.update({"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return identity


# --------------------------------------------------------------------------- app


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="gaot-harness",
        version=__version__,
        description="Service surface over the GAOT-1 kernel. Wraps the CLI; never edits it.",
    )
    app.state.settings = settings
    settings.ensure_dirs()

    router = APIRouter(dependencies=[Depends(require_token)])

    @app.exception_handler(ServiceRefusal)
    def _refusal(_request: Request, exc: ServiceRefusal) -> JSONResponse:
        response = fail(exc.status, exc.code, exc.detail, exc.run_id, **exc.extra)
        response.headers.update(exc.headers)
        return response

    @app.exception_handler(RequestValidationError)
    def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = [
            {"loc": list(item.get("loc", [])), "msg": str(item.get("msg", "")),
             "type": str(item.get("type", ""))}
            for item in exc.errors()
        ]
        return fail(422, "invalid_request", "request body or query did not validate",
                    problems=problems)

    @app.exception_handler(StarletteHTTPException)
    def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Keeps the "every response carries runId" contract true for framework answers.
        return fail(exc.status_code, "http_error",
                    str(exc.detail) if exc.detail else request.url.path)

    @app.exception_handler(admission.AdmissionError)
    def _admission_error(_request: Request, exc: admission.AdmissionError) -> JSONResponse:
        return fail(exc.status, exc.code, exc.detail, **exc.extra)

    @app.exception_handler(escalations.InboxError)
    def _inbox_error(_request: Request, exc: escalations.InboxError) -> JSONResponse:
        return fail(exc.status, exc.code, exc.detail, **exc.extra)

    # ---------------------------------------------------------------- health
    @router.get("/v1/health")
    def health() -> dict:
        licences = kernel.licence_snapshot(settings)
        budget = kernel.budget_snapshot(settings)
        runner_ok = settings.runner_path.is_file()
        status = "ok" if runner_ok and licences.get("ok") and budget.get("ok") else "degraded"
        return {
            "runId": None,
            "status": status,
            "service": SERVICE_NAME,
            "version": __version__,
            "licenceRegister": {
                "full": licences.get("full"),
                "total": licences.get("total"),
                "ok": licences.get("ok"),
                "error": licences.get("error"),
                "states": licences.get("states"),
            },
            "budget": {
                "used": budget.get("used"),
                "window": budget.get("window"),
                "unit": budget.get("unit"),
                "windowHours": budget.get("windowHours"),
                "ok": budget.get("ok"),
                "label": budget.get("label"),
                "error": budget.get("error"),
            },
            "lastRunAt": kernel.last_run_at(settings),
            "kernel": kernel_identity(settings),
            "confirmedWorkUnits": {
                "configured": settings.confirmed_workunits_path is not None,
                "source": str(settings.confirmed_workunits_path) if settings.confirmed_workunits_path else None,
            },
            "paths": settings.public(),
        }

    # ---------------------------------------------------------------- start a run
    @router.post("/v1/runs")
    def start_run(request: Request, body: RunRequest, wait: bool = Query(default=False),
                  waitTimeout: int = Query(default=180, ge=1, le=3600)) -> Any:
        # --- rule 5: the kernel's blocking wait is never granted. Refused before a run
        # id is claimed or the key is spent, because no answer could arrive inside it.
        escalation_wait, wait_report = resolve_escalation_wait(settings, body.escalationWait)
        if escalation_wait is None:
            return fail(400, "escalation_wait_out_of_range", wait_report["reason"], None,
                        escalationWait=wait_report)

        # --- rule 3: no run without a key. A retry must be answerable, not repeated.
        key = (request.headers.get(IDEMPOTENCY_HEADER) or "").strip()
        if not key:
            return fail(400, "idempotency_key_required", MISSING_KEY_DETAIL)
        if not valid_idempotency_key(key):
            return fail(
                400, "invalid_idempotency_key",
                "Idempotency-Key must match [A-Za-z0-9][A-Za-z0-9._:@/+=-]{0,199}",
                key=key,
            )

        fingerprint = request_fingerprint(body)
        store = idempotency.IdempotencyStore(settings)
        try:
            finished = store.claim(key, fingerprint)
        except idempotency.KeyReuse as exc:
            entry = exc.entry or {}
            return fail(
                409, "idempotency_key_reuse",
                "this Idempotency-Key was already used for a different request; a replay "
                "would answer with a run that does not match what was asked for",
                entry.get("runId"), key=key,
            )
        except idempotency.KeyInProgress:
            return fail(
                409, "run_in_progress",
                "another request with this Idempotency-Key is still being admitted",
                key=key,
            )
        except idempotency.StoreBusy as exc:
            return fail(503, "idempotency_store_busy", str(exc), key=key)
        if finished is not None:
            return replay_response(settings, finished)

        finalised = False
        lock = None
        claimed_path = None
        try:
            resolved = admission.resolve_request(
                settings, manifest=body.manifest, work_unit_ids=body.workUnitIds,
                dry_run=body.dryRun,
            )
            manifest = resolved["manifest"]

            if body.runId is not None and not valid_run_id(body.runId):
                return fail(400, "invalid_run_id",
                            "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}", body.runId)

            # --- rules 3 & 4: claim the id (mkdir), then lock it, before any dispatch.
            if body.runId:
                run_id, claimed_path, lock = claim_supplied_run(settings, body.runId)
            else:
                run_id, claimed_path, lock = claim_run(settings)

            # Persist the exact manifest used, so a later resume can prove the fingerprint.
            copy = kernel.manifest_copy_path(settings, run_id)
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

            job = kernel.start_run(
                settings,
                run_id=run_id,
                manifest_path=copy,
                dry_run=body.dryRun,
                unit_timeout=body.unitTimeout,
                run_timeout=body.runTimeout,
                escalation_wait=escalation_wait,
                on_exit=lock.release,      # held for the life of the run, not the request
            )
            if job.get("status") != "running":
                lock.release()             # no child, no supervisor to release it

            # Bounded watch for an immediate escalation. `wait=true` keeps its old
            # meaning — answer when the run reaches a decision point — but a decision now
            # includes an escalation, so it stops there instead of sitting out the block.
            window = float(waitTimeout) if wait else observe_window(
                settings, body.awaitState, body.dryRun)
            state = lifecycle.wait_for_state(settings, run_id, lifecycle.DECISION_STATES,
                                             window)
            job = kernel.job_status(settings, run_id) or job

            response = {
                "runId": run_id,
                "status": job.get("status"),
                "state": state["state"],
                "dryRun": body.dryRun,
                "idempotent_replay": False,
                "admitted": {
                    "origin": resolved["origin"],
                    "units": [unit["work_unit"] for unit in manifest["units"]],
                    "confirmedRefs": resolved["confirmedRefs"],
                    "registry": resolved["registry"],
                },
                "escalationWait": wait_report,
                "escalationId": (state["pendingEscalationIds"][0]
                                 if state["pendingEscalationIds"] else None),
                "escalationIds": state["pendingEscalationIds"],
                "escalations": state["escalations"],
                "resume": state["resume"],
                "nextAction": state["nextAction"],
                "observedForSeconds": round(window, 3),
                "job": {
                    "pid": job.get("pid"),
                    "returnCode": job.get("returnCode"),
                    "logPath": job.get("logPath"),
                    "error": job.get("error"),
                },
                "runDir": str(settings.runs_dir / run_id),
            }
            store.complete(key, run_id, response)
            finalised = True
            if state["state"] == lifecycle.STATE_AWAITING_ESCALATION:
                # 202: the request is answered now; the run is waiting on a human. The
                # connection is never held open on the kernel's escalation clock.
                return JSONResponse(status_code=202, content=response)
            return response
        finally:
            if not finalised:
                # Nothing was dispatched: hand the key back and drop the claim, so a
                # corrected retry is not poisoned by this attempt.
                if lock is not None:
                    lock.release()
                if claimed_path is not None:
                    kernel.discard_run_dir(claimed_path)
                store.abandon(key)

    # ---------------------------------------------------------------- run manifest
    @router.get("/v1/runs")
    def list_runs(cursor: str | None = Query(default=None),
                  limit: int = Query(default=50, ge=1, le=200)) -> Any:
        if not settings.runs_dir.is_dir():
            return {"runId": None, "runs": [], "nextCursor": None, "total": 0}
        ids = sorted(
            (path.name for path in settings.runs_dir.iterdir()
             if path.is_dir() and valid_run_id(path.name)),
            reverse=True,
        )
        try:
            start = int(cursor) if cursor else 0
        except ValueError:
            start = 0
        start = max(0, start)
        page = ids[start:start + limit]
        runs = []
        for run_id in page:
            try:
                runs.append(with_lifecycle(settings, run_id, project_run(settings, run_id)))
            except Exception as exc:  # a broken run must not hide the others
                runs.append({"runId": run_id, "status": "unreadable", "error": str(exc)})
        next_cursor = str(start + limit) if start + limit < len(ids) else None
        return {"runId": None, "runs": runs, "nextCursor": next_cursor, "total": len(ids)}

    @router.get("/v1/runs/{run_id}/chain")
    def get_chain(run_id: str) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        if not (settings.runs_dir / run_id).is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        view = LedgerView(settings, run_id)
        report = view.report
        return {
            "runId": run_id,
            "chainValid": report["chainValid"],
            "firstBreakSeq": report["firstBreakSeq"],
            "firstBreakReason": report["firstBreakReason"],
            "seqContiguous": report["seqContiguous"],
            "seqBreakSeq": report["seqBreakSeq"],
            "entryCount": report["entryCount"],
            "kinds": report["kinds"],
            "runStartPresent": report["runStartPresent"],
            "runEndPresent": report["runEndPresent"],
            "tornTail": report["tornTail"],
        }

    @router.get("/v1/runs/{run_id}/verification")
    def get_verification(run_id: str) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        run_dir = settings.runs_dir / run_id
        if not run_dir.is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        verifier = settings.verifier_path
        if not verifier.is_file():
            return fail(503, "verifier_unavailable", f"verifier not found: {verifier}", run_id)
        try:
            proc = kernel.probe(
                [settings.python, str(verifier), str(run_dir), "--json"],
                settings.repo_root,
                settings.probe_timeout_s,
            )
        except Exception as exc:
            return fail(503, "verifier_unavailable", f"{type(exc).__name__}: {exc}", run_id)
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            return fail(502, "verification_unreadable",
                        (proc.stderr or proc.stdout or "verifier returned no JSON")[-500:], run_id)
        if isinstance(result, dict):
            result.setdefault("runId", run_id)
            result["exitCode"] = proc.returncode
            return result
        return fail(502, "verification_unreadable", "verifier JSON is not an object", run_id)

    @router.get("/v1/runs/{run_id}/events")
    def get_events(run_id: str, after: int = Query(default=0, ge=0)) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        if not (settings.runs_dir / run_id).is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        entries = redact_entries(LedgerView(settings, run_id).entries())

        def generate():
            for entry in entries:
                seq = entry.get("seq")
                if not isinstance(seq, int) or seq <= after:
                    continue
                yield json.dumps({
                    "runId": run_id,
                    "seq": seq,
                    "ts_utc": entry.get("ts_utc"),
                    "kind": entry.get("kind"),
                    "payload": entry.get("payload"),
                }, sort_keys=True) + "\n"

        return StreamingResponse(generate(), media_type="application/x-ndjson")

    @router.get("/v1/runs/{run_id}")
    def get_run(run_id: str, include_ledger: bool = Query(default=False)) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        exists = (settings.runs_dir / run_id).is_dir()
        if not exists:
            job = kernel.job_status(settings, run_id)
            if not job:
                return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
            return with_lifecycle(settings, run_id, {
                "runId": run_id,
                "status": job.get("status") or "starting",
                "manifest": None,
                "manifestAvailable": False,
                "startedAt": job.get("startedAt"),
                "job": {"status": job.get("status"), "pid": job.get("pid"),
                        "returnCode": job.get("returnCode"), "logPath": job.get("logPath"),
                        "liveness": job.get("liveness"),
                        "livenessReason": job.get("livenessReason")},
            })
        return with_lifecycle(settings, run_id,
                              project_run(settings, run_id, include_ledger=include_ledger))

    # ---------------------------------------------------------------- ledger
    @router.get("/v1/runs/{run_id}/ledger")
    def get_ledger(run_id: str) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        if not (settings.runs_dir / run_id).is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        view = LedgerView(settings, run_id)
        report = view.report
        status, job = run_status(settings, run_id)
        return {
            "runId": run_id,
            "status": status,
            # Every path that serialises ledger entries redacts them — this endpoint used
            # to hand back the raw file, so `details.provider_receipts` and
            # `details.provider_error` were readable here after being stripped elsewhere.
            "entries": redact_entries(report["entries"]),
            "entriesRedacted": True,
            "entryCount": report["entryCount"],
            "chainValid": report["chainValid"],
            "firstBreakSeq": report["firstBreakSeq"],
            "firstBreakReason": report["firstBreakReason"],
            "seqContiguous": report["seqContiguous"],
            "seqBreakSeq": report["seqBreakSeq"],
            "kinds": report["kinds"],
            "runStartPresent": report["runStartPresent"],
            "runEndPresent": report["runEndPresent"],
            "tornTail": report["tornTail"],
            "parseErrorIndex": report["parseErrorIndex"],
            "ledgerPath": str(view.path),
        }

    # ---------------------------------------------------------------- unit outcome
    @router.get("/v1/runs/{run_id}/units/{work_unit_id}")
    def get_unit(run_id: str, work_unit_id: str) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        if not valid_unit_id(work_unit_id):
            return fail(400, "invalid_work_unit_id", "work unit id has an unsupported form",
                        run_id)
        if not (settings.runs_dir / run_id).is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        unit = project_unit(settings, run_id, work_unit_id)
        if unit is None:
            return fail(404, "unit_not_found",
                        f"{work_unit_id!r} is neither in manifest.json nor the ledger of {run_id!r}",
                        run_id)
        return unit

    # ---------------------------------------------------------------- resume
    @router.post("/v1/runs/{run_id}/resume")
    def resume_run(run_id: str, body: ResumeRequest | None = None) -> Any:
        if not valid_run_id(run_id):
            return fail(400, "invalid_run_id", "runId must match [A-Za-z0-9][A-Za-z0-9._-]{0,119}",
                        run_id)
        if not (settings.runs_dir / run_id).is_dir():
            return fail(404, "run_not_found", f"no run directory for {run_id!r}", run_id)
        current = kernel.job_status(settings, run_id)
        if current and current.get("status") == "running":
            # Only a live pid gets here: job_status downgrades a "running" record whose
            # process is gone to "crashed", so a restarted service no longer answers 409
            # forever for a run that no longer exists.
            return fail(409, "run_in_progress", "this run is still dispatching", run_id,
                        pid=current.get("pid"), liveness=current.get("liveness"))

        state = lifecycle.run_state(settings, run_id)
        if state["state"] in lifecycle.ESCALATION_STATES:
            # Answering is not resuming (PRD §5 rule 5). Resuming with the question still
            # open would park the same unit on the same question a second time.
            return fail(
                409, "escalation_unanswered", state["resume"]["reason"], run_id,
                state=state["state"],
                pendingEscalationIds=state["pendingEscalationIds"],
                answerEndpoints=state["resume"].get("answerEndpoints", []),
            )

        eligibility = resume_eligibility(settings, run_id, (body.manifest if body else None))
        if not eligibility["eligible"]:
            # Refused, never softened: the kernel would create a new run directory,
            # find no ledger, and re-run every unit while reporting success.
            return fail(409, "run_not_resumable", eligibility["reason"], run_id,
                        eligibility={k: v for k, v in eligibility.items() if k != "manifest"})

        stored = kernel.manifest_copy_path(settings, run_id)
        manifest = eligibility["manifest"]

        # A resume must not silently upgrade a dry run into a real one. The job record is
        # the only proof of the original posture; without it, refuse rather than guess.
        job_record = kernel.read_job(settings, run_id) or {}
        recorded_dry = job_record.get("dryRun")
        requested_dry = body.dryRun if body else None
        if recorded_dry is not None and requested_dry is not None \
                and bool(requested_dry) != bool(recorded_dry):
            # A dry run never dispatched a unit; "resuming" it as a real run would spend
            # budget on work no admission ever confirmed (invariant 9, admission rule 2).
            # The reverse is refused for the same reason the record exists: a dry resume of
            # a real run would overwrite its evidence with wiring outcomes.
            return fail(
                409, "resume_posture_conflict",
                f"this run was recorded with dryRun={bool(recorded_dry)} and cannot be "
                f"resumed with dryRun={bool(requested_dry)}; the posture is a property of "
                "the run, not of the resume request",
                run_id,
                recordedDryRun=bool(recorded_dry),
                requestedDryRun=bool(requested_dry),
                remedy=("start a real run from confirmed WorkUnits instead of resuming a "
                        "dry run" if requested_dry is False else
                        "resume it with dryRun=false, or start a new dry run"),
            )
        if recorded_dry is not None:
            dry_run = bool(recorded_dry)
        elif requested_dry is not None:
            dry_run = bool(requested_dry)
        else:
            return fail(
                409, "resume_posture_unknown",
                "this service has no job record for the run, so it cannot prove whether the "
                "original dispatch was a dry run; resuming blind could spend real budget. "
                "Supply dryRun explicitly.",
                run_id,
            )

        # Admission runs on the resume path too: re-dispatching units is exactly what a
        # start does, so invariant 9 applies with the posture the run is actually resumed
        # under. Paths are re-validated here as well — a run directory is not a licence to
        # hand the kernel a boundary it would mkdir outside the repo.
        try:
            admitted = admission.admit_manifest(settings, manifest, dry_run=dry_run,
                                                origin={"type": "resume"})
        except admission.AdmissionError as exc:
            return fail(exc.status, exc.code, exc.detail, run_id, **exc.extra)

        if not stored.is_file():
            stored.parent.mkdir(parents=True, exist_ok=True)
            stored.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

        # Rule 4 applies to resume too: one dispatch per run directory, for the life of
        # the run. A resume of a run that is already dispatching is refused, not queued.
        try:
            lock = runlock.RunLock(settings, run_id).acquire()
        except runlock.RunInProgress as exc:
            return fail(409, "run_in_progress", "this run is still dispatching", run_id,
                        holder=exc.holder)

        dispatched = False
        try:
            job = kernel.start_run(
                settings, run_id=run_id, manifest_path=stored,
                dry_run=dry_run,
                resume=True,
                on_exit=lock.release,
            )
            dispatched = job.get("status") == "running"
        finally:
            if not dispatched:
                lock.release()
        return {
            "runId": run_id,
            "status": job.get("status"),
            "state": lifecycle.run_state(settings, run_id)["state"],
            "resumed": True,
            "dryRun": dry_run,
            "admitted": {
                "origin": admitted["origin"],
                "units": [unit["work_unit"] for unit in admitted["manifest"]["units"]],
                "confirmedRefs": admitted["confirmedRefs"],
                "registry": admitted["registry"],
            },
            "eligibility": {k: v for k, v in eligibility.items() if k != "manifest"},
            "job": {"pid": job.get("pid"), "returnCode": job.get("returnCode"),
                    "logPath": job.get("logPath"), "error": job.get("error")},
        }

    # ---------------------------------------------------------------- inbox
    @router.get("/v1/inbox")
    def get_inbox() -> dict:
        return escalations.list_pending(settings)

    @router.post("/v1/inbox/{inbox_id}/answer")
    def answer_escalation(inbox_id: str, body: AnswerRequest) -> Any:
        receipt = escalations.answer(
            settings, inbox_id,
            reply=body.answer, answered_by=body.answeredBy, rationale=body.rationale,
        )
        # Recording an answer never resumes the run. The run state says whether the kernel
        # would even accept a resume, so the caller is not left guessing.
        state = lifecycle.run_state(settings, receipt["runId"])
        receipt["runState"] = state["state"]
        receipt["pendingEscalationIds"] = state["pendingEscalationIds"]
        receipt["resume"] = state["resume"]
        if not receipt.get("nextAction"):
            receipt["nextAction"] = state["nextAction"]
        return receipt

    app.include_router(router)

    @app.get("/")
    def root() -> dict:
        return {
            "runId": None,
            "service": SERVICE_NAME,
            "version": __version__,
            "endpoints": [
                "GET /v1/health",
                "POST /v1/runs",
                "GET /v1/runs/{runId}",
                "GET /v1/runs/{runId}/ledger",
                "GET /v1/runs/{runId}/units/{wu}",
                "POST /v1/runs/{runId}/resume",
                "GET /v1/inbox",
                "POST /v1/inbox/{id}/answer",
            ],
            "escalationIdForm": "<runId>~<workUnitId>",
            "runStates": list(lifecycle.STATES),
            "auth": "Authorization: Bearer <GAOT_HARNESS_TOKEN>",
        }

    return app


app = create_app()
