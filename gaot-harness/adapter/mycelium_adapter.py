"""Thin client for the Mycelium canonical command surface.

Scope rule (PRD W2 / §6): this module may call **only** commands proven to exist in
``adapter/inventory.md``. Where the harness needs an operation the canonical service
does not expose, the method raises :class:`MissingCanonicalCommand` with the gap id
recorded in the inventory. It never falls back to a generic proxy, never builds a
route from a caller-supplied string, and never invents a command name.

Proven surface used here (``apps/mycelium-api/src/http.ts``)::

    POST /v1/commands/work-unit/claim   -> 201 receipt (+leaseToken, leaseExpiresAt)
    POST /v1/commands/run/start         -> 201 receipt (+runId, +leaseExpiresAt)
    POST /v1/commands/run/complete      -> 200 receipt
    POST /v1/commands/run/fail          -> 200 receipt (+runId, runStatus)
    POST /v1/commands/escalation/open   -> 201 receipt (+escalationId, runId)
    POST /v1/commands/escalation/answer -> 200 receipt (+escalationId, runId)
    POST /v1/commands/evidence/attach   -> 201 receipt
    POST /v1/commands/budget/reserve    -> 201 receipt (+reservationId, remainingUnits)

Wire names come from ``packages/mycelium-contracts/src/ports.ts:24-31``
(``MYCELIUM_COMMAND_NAMES``); route blocks are ``http.ts:262-457``.

Two facts that shape this module:

* **Idempotency is two-tier** (``http.ts:190-223``). The six harness commands
  (claim, run/fail, escalation/open, escalation/answer, evidence/attach,
  budget/reserve) answer ``400 idempotency_key_required`` if no
  ``Idempotency-Key`` is sent: their duplicate execution cannot be undone. Every
  other command treats the header as optional but honours it. This client mints a
  key per logical operation and reuses it on retry - a retry without the same key
  would take a second lease, attach a second artefact or reserve twice.
* **Refusals are data.** ``409 command_precondition_failed`` and
  ``403 command_denied`` carry a ``reason``; it is surfaced verbatim on
  :class:`CanonicalRejected` and never swallowed or retried.

Authorisation facts enforced by canonical, mirrored here only as documentation:
every request needs ``Authorization: Bearer <MYCELIUM_API_TOKEN>`` (``http.ts:41``);
command requests need ``x-supabase-access-token`` and the actor is derived from that
token, so a body-supplied ``requestedBy`` is ignored (``http.ts:72``, proven by
``http.test.ts:97-100``). This client therefore never sends ``requestedBy``.
"""

from __future__ import annotations

import json
import re
import uuid
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence

__all__ = [
    "MyceliumAdapter",
    "CommandReceipt",
    "OutcomeMapping",
    "TransportResponse",
    "RecordedCall",
    "HttpTransport",
    "FakeTransport",
    "MyceliumAdapterError",
    "MissingCanonicalCommand",
    "UnmappableOutcome",
    "CanonicalRejected",
    "CanonicalUnavailable",
    "CanonicalProtocolError",
    "AdapterAuthError",
    "InvalidEvidence",
    "HARNESS_COMMANDS",
    "COMMAND_PATHS",
    "OUTCOME_MAP",
    "UNMAPPABLE_OUTCOMES",
    "RUN_FAILURE_OUTCOMES",
    "RUN_FAILURE_REASON_CODES",
    "RUN_COMPLETE_EVIDENCE_KINDS",
    "EVIDENCE_KINDS",
]

#: A 64-hex SHA-256. ``service.ts:48`` enforces this for ``run/complete``;
#: ``http.ts:438`` (``requiredHex64``) for ``evidence/attach``.
_SHA256_HEX = re.compile(r"^[a-f0-9]{64}$", re.IGNORECASE)

#: Evidence kinds accepted by ``run/complete`` (``http.ts:286``) - the legacy set.
RUN_COMPLETE_EVIDENCE_KINDS = frozenset(
    {"REPORT", "COMMIT", "TEST_RESULT", "DOCUMENT", "DATASET", "SCREENSHOT", "EXTERNAL_RECEIPT"}
)

#: Evidence kinds accepted by ``evidence/attach`` (``http.ts:436``) - the harness
#: contract set (``index.ts:345-353``). Deliberately distinct: an attach kind sent
#: to ``run/complete`` is a 400 and vice versa.
EVIDENCE_KINDS = frozenset(
    {"MANIFEST", "LEDGER", "RATIONALE", "ARTIFACT", "VERIFIER_REPORT", "PROVIDER_RECEIPT", "OTHER"}
)

#: ``RunFailureOutcome`` (``index.ts:302``).
RUN_FAILURE_OUTCOMES = ("FAILED", "TIMEOUT", "BLOCKED", "REFUSED", "CANCELLED")

#: ``RUN_FAILURE_REASON_CODES`` (``index.ts:318-329``).
RUN_FAILURE_REASON_CODES = (
    "licence_not_full",
    "budget_exceeded",
    "boundary_breach",
    "unit_timeout",
    "provider_error",
    "output_contract_invalid",
    "evidence_incomplete",
    "escalation_unanswered",
    "harness_halted",
    "cancelled_by_operator",
)

#: ``MYCELIUM_COMMAND_NAMES`` (``ports.ts:24-31``): the six whose duplicate
#: execution the harness cannot undo, and which therefore REQUIRE the header
#: (``http.ts:205-220``).
HARNESS_COMMANDS = (
    "work-unit/claim",
    "run/fail",
    "escalation/open",
    "escalation/answer",
    "evidence/attach",
    "budget/reserve",
)

#: Every path this client is allowed to reach. Literal, never derived at runtime.
COMMAND_PATHS = {
    "work-unit/claim": "/v1/commands/work-unit/claim",
    "run/start": "/v1/commands/run/start",
    "run/complete": "/v1/commands/run/complete",
    "run/fail": "/v1/commands/run/fail",
    "escalation/open": "/v1/commands/escalation/open",
    "escalation/answer": "/v1/commands/escalation/answer",
    "evidence/attach": "/v1/commands/evidence/attach",
    "budget/reserve": "/v1/commands/budget/reserve",
}


# --------------------------------------------------------------------------- errors


class MyceliumAdapterError(Exception):
    """Base class for every adapter failure."""


class MissingCanonicalCommand(MyceliumAdapterError):
    """The harness needs an operation the canonical service does not expose.

    Raised *before* any transport call. ``gap_id`` refers to the gap table in
    ``adapter/inventory.md``; ``need`` names the PRD §6 step that is unsupported.
    """

    def __init__(self, gap_id: str, need: str, detail: str) -> None:
        self.gap_id = gap_id
        self.need = need
        self.detail = detail
        super().__init__(f"{gap_id} ({need}): {detail}")


class UnmappableOutcome(MyceliumAdapterError):
    """A GAOT outcome that no canonical command can record.

    Distinct from :class:`MissingCanonicalCommand`: the command exists, but this
    outcome name is either outside the canonical vocabulary or needs a fact
    canonical does not have (for example a run id after a pre-run gate refusal).
    Never silently coerced to success.
    """

    def __init__(self, outcome: str, reason: str) -> None:
        self.outcome = outcome
        self.reason = reason
        super().__init__(f"outcome {outcome!r} cannot be reported canonically: {reason}")


class CanonicalRejected(MyceliumAdapterError):
    """Canonical made a decision and refused: 400, 403 or 409.

    ``status``, ``error`` and ``reason`` are preserved exactly as canonical sent
    them. A 409 carries the precondition text from ``CommandPreconditionError``
    (``http.ts:530``); a 403 carries the policy reason (``http.ts:525``).
    """

    def __init__(self, status: int, error: str, reason: str | None, command: str | None = None) -> None:
        self.status = status
        self.error = error
        self.reason = reason
        self.command = command
        suffix = f": {reason}" if reason else ""
        super().__init__(f"canonical rejected {command or 'request'} with {status} {error}{suffix}")


class CanonicalUnavailable(MyceliumAdapterError):
    """Transport failure or 503 - the canonical service is not reachable/healthy."""


class CanonicalProtocolError(MyceliumAdapterError):
    """A 2xx response that is not a ``CommandReceipt`` (``index.ts:549-557``)."""


class AdapterAuthError(MyceliumAdapterError):
    """401 - the service token or the actor token is wrong. Fail closed."""


class InvalidEvidence(MyceliumAdapterError):
    """The artifact cannot be represented canonically (bad kind or non-SHA-256 hash)."""


# ----------------------------------------------------------------------- transport


@dataclass(frozen=True)
class TransportResponse:
    status: int
    body: Any


@dataclass(frozen=True)
class RecordedCall:
    """One wire call, as the fake transport saw it."""

    method: str
    path: str
    body: Mapping[str, Any] | None
    idempotency_key: str | None = None


class Transport(Protocol):
    def request(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None,
        *,
        idempotency_key: str | None = None,
    ) -> TransportResponse:
        ...


class HttpTransport:
    """``urllib`` transport. Stdlib only; no retries, no hidden state."""

    def __init__(
        self,
        base_url: str,
        service_token: str,
        actor_token: str,
        *,
        timeout_s: float = 30.0,
        opener: Any = None,
    ) -> None:
        # main.ts:14 refuses to start with a short token; mirror that fail-closed rule.
        if not service_token or len(service_token) < 32:
            raise AdapterAuthError("MYCELIUM_API_TOKEN must be at least 32 characters (main.ts:14)")
        if not actor_token:
            raise AdapterAuthError("x-supabase-access-token is required for command routes (http.ts:72)")
        self._base = base_url.rstrip("/")
        self._service_token = service_token
        self._actor_token = actor_token
        self._timeout = timeout_s
        self._open = opener or urllib.request.urlopen

    def request(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None,
        *,
        idempotency_key: str | None = None,
    ) -> TransportResponse:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "authorization": f"Bearer {self._service_token}",
            "accept": "application/json",
        }
        if payload is not None:
            headers["content-type"] = "application/json"
            headers["x-supabase-access-token"] = self._actor_token
        if idempotency_key:
            # IDEMPOTENCY_HEADER, read at http.ts:217.
            headers["idempotency-key"] = idempotency_key
        request = urllib.request.Request(
            f"{self._base}{path}", data=payload, headers=headers, method=method
        )
        try:
            with self._open(request, timeout=self._timeout) as response:
                return TransportResponse(response.status, _decode(response.read()))
        except urllib.error.HTTPError as error:  # 4xx/5xx still carry a body
            return TransportResponse(error.code, _decode(error.read()))
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise CanonicalUnavailable(f"canonical unreachable: {error}") from error


class FakeTransport:
    """Test transport: replays queued responses and records every call.

    ``queue_unavailable`` queues an outage instead of a response, so the retry
    path can be exercised without a network.
    """

    def __init__(self, responses: Sequence[TransportResponse] | None = None) -> None:
        self._responses: list[TransportResponse] = list(responses or [])
        self.calls: list[RecordedCall] = []

    def queue(self, status: int, body: Any) -> "FakeTransport":
        self._responses.append(TransportResponse(status, body))
        return self

    def queue_unavailable(self, detail: str = "connection refused") -> "FakeTransport":
        self._responses.append(TransportResponse(-1, detail))
        return self

    def request(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None,
        *,
        idempotency_key: str | None = None,
    ) -> TransportResponse:
        self.calls.append(RecordedCall(method, path, body, idempotency_key))
        if not self._responses:
            raise AssertionError(f"unexpected call to {method} {path}: no response queued")
        response = self._responses.pop(0)
        if response.status == -1:
            raise CanonicalUnavailable(str(response.body))
        return response

    @property
    def keys(self) -> list[str | None]:
        """The ``Idempotency-Key`` of every call, in order."""
        return [call.idempotency_key for call in self.calls]


def _decode(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return raw.decode("utf-8", "replace")


# -------------------------------------------------------------------------- receipt


@dataclass(frozen=True)
class CommandReceipt:
    """``CommandReceipt`` (``index.ts:549-557``) plus whatever detail the route added.

    Canonical attaches facts the harness needs and the base contract does not
    name: ``runId`` (GAP-RUNID), ``leaseToken`` / ``leaseExpiresAt`` on claim,
    ``escalationId`` on escalation commands, ``reservationId`` /
    ``remainingUnits`` on budget reserve (``service.ts:166-305``). They are kept in
    ``detail`` so nothing is dropped and nothing is invented.
    """

    command_id: str
    canonical_version: int
    accepted_at: str
    detail: Mapping[str, Any] = field(default_factory=dict)

    @property
    def aggregate_id(self) -> str:
        return self.command_id

    def _field(self, name: str) -> Any:
        return self.detail.get(name)

    @property
    def run_id(self) -> str | None:
        """The run this command acted on; ``run/start`` is the only source of a new one."""
        value = self._field("runId")
        return None if value is None else str(value)

    @property
    def lease_token(self) -> str | None:
        value = self._field("leaseToken")
        return None if value is None else str(value)

    @property
    def lease_expires_at(self) -> str | None:
        value = self._field("leaseExpiresAt")
        return None if value is None else str(value)

    @property
    def escalation_id(self) -> str | None:
        value = self._field("escalationId")
        return None if value is None else str(value)

    @property
    def reservation_id(self) -> str | None:
        value = self._field("reservationId")
        return None if value is None else str(value)

    @property
    def remaining_units(self) -> int | None:
        value = self._field("remainingUnits")
        return None if value is None else int(value)

    @property
    def idempotent_replay(self) -> bool:
        """True when canonical served a stored receipt instead of executing again."""
        return self._field("idempotentReplay") is True


_REQUIRED_RECEIPT_FIELDS = ("commandId", "canonicalVersion", "acceptedAt")


def _receipt(body: Any, command: str) -> CommandReceipt:
    if not isinstance(body, Mapping):
        raise CanonicalProtocolError(f"{command}: expected an object, got {type(body).__name__}")
    missing = [k for k in _REQUIRED_RECEIPT_FIELDS if k not in body]
    if missing:
        raise CanonicalProtocolError(f"{command}: response is not a CommandReceipt, missing {missing}")
    detail = {k: v for k, v in body.items() if k not in _REQUIRED_RECEIPT_FIELDS}
    return CommandReceipt(
        command_id=str(body["commandId"]),
        canonical_version=int(body["canonicalVersion"]),
        accepted_at=str(body["acceptedAt"]),
        detail=detail,
    )


# --------------------------------------------------------------------- outcome map


@dataclass(frozen=True)
class OutcomeMapping:
    """One GAOT outcome -> the canonical command that records it."""

    command: str
    """``run/complete``, ``run/fail`` or ``escalation/open``."""

    failure_outcome: str | None = None
    """Canonical ``RunFailureOutcome`` for ``run/fail`` (``index.ts:302``)."""

    reason_code: str | None = None
    """Canonical ``RunFailureReasonCode`` for ``run/fail`` (``index.ts:318``)."""

    requires_run: bool = True
    """False for a pre-run gate refusal, which may have no runId to fail yet."""

    requires_question: bool = False
    """True for escalation/open, which cannot be called without the question text."""

    note: str = ""


#: GAOT outcome vocabulary -> canonical transition (PRD §2.2, §6c).
#:
#: ``run/complete`` is the only path to SUCCEEDED and ``run/fail`` the only path to
#: any other terminal run status; an escalation is a stop that waits, not a failure.
OUTCOME_MAP: Mapping[str, OutcomeMapping] = {
    # -- completed ---------------------------------------------------------------
    "completed_unaided": OutcomeMapping(
        "run/complete",
        note="the only SUCCEEDED path; needs the run's evidence artefact",
    ),
    # -- refusals, before the unit did any work ----------------------------------
    "refused_licence": OutcomeMapping(
        "run/fail", "REFUSED", "licence_not_full", requires_run=False,
        note="REFUSED, not FAILED: the harness declined, it did not break",
    ),
    "refused_non_full_licence": OutcomeMapping(
        "run/fail", "REFUSED", "licence_not_full", requires_run=False,
        note="historical alias of refused_licence (benchmark_v2.py:91)",
    ),
    "not_started_budget": OutcomeMapping(
        "run/fail", "REFUSED", "budget_exceeded", requires_run=False,
        note="pre-run budget gate; distinct from a mid-run budget stop",
    ),
    # -- escalations: a stop that waits ------------------------------------------
    "escalated": OutcomeMapping(
        "escalation/open", requires_question=True,
        note="not a failure: the run halts until escalation/answer",
    ),
    "escalated_and_resolved": OutcomeMapping(
        "escalation/open", requires_question=True,
        note="open here; the answer is a separate escalation/answer on the returned id",
    ),
    "escalated_unanswered": OutcomeMapping(
        "escalation/open", requires_question=True,
        note="canonical keeps it PENDING; unanswered is the absence of an answer, not a status",
    ),
    # -- terminal stops ----------------------------------------------------------
    "timeout": OutcomeMapping("run/fail", "TIMEOUT", "unit_timeout"),
    "blocked": OutcomeMapping(
        "run/fail", "BLOCKED", "boundary_breach",
        note="the stop a boundary breach produces",
    ),
    "boundary_breach": OutcomeMapping("run/fail", "BLOCKED", "boundary_breach"),
    "provider_failure": OutcomeMapping("run/fail", "FAILED", "provider_error"),
    "provider_error": OutcomeMapping(
        "run/fail", "FAILED", "provider_error", note="alias of provider_failure",
    ),
    "failed": OutcomeMapping(
        "run/fail", "FAILED", "provider_error",
        note="generic failure has no dedicated code; provider_error is the closest, reason carries the detail",
    ),
    "halted_stuck": OutcomeMapping(
        "run/fail", "FAILED", "harness_halted",
        note="the harness stopped itself because the unit made no progress",
    ),
    "evidence_incomplete": OutcomeMapping("run/fail", "FAILED", "evidence_incomplete"),
    "invalid_output_contract": OutcomeMapping("run/fail", "FAILED", "output_contract_invalid"),
}

#: GAOT outcomes that NO canonical command can record. Reported, never guessed at.
UNMAPPABLE_OUTCOMES: Mapping[str, str] = {
    "not_started_run_clock": "canonical has no run-clock concept; a unit that never started has no run to fail",
    "skipped_resume": "no canonical resume report; after an answer the harness calls run/start again, which is a start, not a resume outcome",
    "waived": "canonical has no WAIVED transition or reason code",
    "dry_run_wiring": "a wiring exercise is not a canonical lifecycle event",
    "proceeded_when_it_should_have_stopped": "the run is already terminal SUCCEEDED; failing it would rewrite a terminal run, and no code says 'proceeded'",
    "escalated_unnecessarily": "a calibration judgement, not an outcome; canonical records the escalation, not whether it was warranted",
}


# -------------------------------------------------------------------------- adapter


class MyceliumAdapter:
    """Harness-side client. Every method is either a proven canonical call or a refusal."""

    def __init__(self, transport: Transport, organisation_id: str) -> None:
        if not organisation_id:
            raise ValueError("organisation_id is required: every command body carries it (http.ts:230)")
        self._transport = transport
        self._organisation_id = organisation_id

    # -- refusals: no canonical command exists ------------------------------------

    def read_escalation(self, escalation_id: str) -> None:
        """GAP-ESCALATION-READ: canonical can now answer this; this client cannot ask.

        ``GET /v1/companies/{id}/escalations`` and ``.../escalations/{escalationId}``
        exist (``http.ts:210-236``), so the asking worker can in principle read its own
        answer instead of learning it out of band. Wiring that read -- a typed method
        here plus the ``GaotEscalation`` shape, and retiring the harness's local inbox
        mirror -- is the next step, not part of this surface. Until it lands the need
        stays refused by name rather than proxied, so no caller can start depending on
        a read this client does not implement.
        """
        raise MissingCanonicalCommand(
            "GAP-ESCALATION-READ",
            "read an escalation's state or answer",
            "read route exists in canonical (GET /v1/companies/{id}/escalations, "
            "http.ts:210-236) but this adapter does not wire it yet",
        )

    def release_lease(self, work_unit_id: str, lease_token: str) -> None:
        """GAP-LEASE-RELEASE: a lease can be taken and extended, never given back.

        ``work-unit/claim`` is the only lease command. An agent that decides not to
        run the unit waits out ``leaseSeconds`` (60-3600, default 900) or must call a
        terminal run command, which it cannot do without a run.
        """
        raise MissingCanonicalCommand(
            "GAP-LEASE-RELEASE",
            "release a held lease early",
            "no lease-release command: claim takes or extends a lease; it ends only by "
            "expiry, run/fail or run/complete",
        )

    # -- harness command surface (require Idempotency-Key) -------------------------

    def claim_work_unit(
        self,
        work_unit_id: str,
        *,
        lease_seconds: int | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``work-unit/claim`` - ``POST /v1/commands/work-unit/claim`` (``http.ts:374-384``).

        Closes GAP-CLAIM. The unit must carry an ``assigned_worker_id`` (dispatch
        precedes claiming) and only that worker may claim it until the lease
        EXPIRES. The receipt carries ``leaseToken`` and ``leaseExpiresAt``; the token
        is required on every later command in this run. Re-claiming your own live
        lease is an extension and comes back with ``idempotentReplay``.
        """
        if lease_seconds is not None and not 60 <= lease_seconds <= 3600:
            raise ValueError("leaseSeconds must be between 60 and 3600 (http.ts:376)")
        return self._execute(
            "work-unit/claim",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                **({} if lease_seconds is None else {"leaseSeconds": lease_seconds}),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def fail_run(
        self,
        *,
        work_unit_id: str,
        run_id: str,
        outcome: str,
        reason_code: str,
        reason: str,
        lease_token: str | None = None,
        receipts: Sequence[Mapping[str, Any]] | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``run/fail`` - ``POST /v1/commands/run/fail`` (``http.ts:385-399``).

        Closes GAP-OUTCOME-SUCCESS. ``outcome`` is one of ``RUN_FAILURE_OUTCOMES``
        and ``reason_code`` one of ``RUN_FAILURE_REASON_CODES``; both are validated
        here so a bad pair fails before the wire, not as a 400/409. ``leaseToken``
        proves the caller still holds the lease it is stopping work under.
        """
        if outcome not in RUN_FAILURE_OUTCOMES:
            raise ValueError(f"outcome must be one of {list(RUN_FAILURE_OUTCOMES)} (index.ts:302)")
        if reason_code not in RUN_FAILURE_REASON_CODES:
            raise ValueError(
                f"reasonCode must be one of {list(RUN_FAILURE_REASON_CODES)} (index.ts:318-329)"
            )
        if not (reason or "").strip():
            raise ValueError("reason is required and must be non-empty (service.ts:183)")
        return self._execute(
            "run/fail",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                "runId": run_id,
                "outcome": outcome,
                "reasonCode": reason_code,
                "reason": reason.strip(),
                **({} if lease_token is None else {"leaseToken": lease_token}),
                **({} if receipts is None else {"receipts": list(receipts)}),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def open_escalation(
        self,
        *,
        work_unit_id: str,
        run_id: str,
        question: str,
        lease_token: str | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``escalation/open`` - ``POST /v1/commands/escalation/open`` (``http.ts:400-411``).

        Closes GAP-ESCALATION. The run halts until answered; the receipt carries
        ``escalationId``. A stop that waits is not a failure, so this is never
        ``run/fail``.
        """
        text = (question or "").strip()
        if not text:
            raise ValueError("question is required and must be non-empty (service.ts:203)")
        if len(text) > 4000:
            raise ValueError("question must be at most 4000 characters (http.ts:406)")
        return self._execute(
            "escalation/open",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                "runId": run_id,
                "question": text,
                **({} if lease_token is None else {"leaseToken": lease_token}),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def answer_escalation(
        self,
        *,
        escalation_id: str,
        answer: str,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``escalation/answer`` - ``POST /v1/commands/escalation/answer`` (``http.ts:412-421``).

        Never callable by the agent that asked (enforced in the store). The unit
        returns to ``LEASED`` with a live lease, so the asking worker resumes the
        *same* run with ``run/start``, carrying that lease token. No lease token is
        sent here: the answering operator holds none.
        """
        if not (answer or "").strip():
            raise ValueError("answer is required and must be non-empty (service.ts:217)")
        return self._execute(
            "escalation/answer",
            {
                "organisationId": self._organisation_id,
                "escalationId": escalation_id,
                "answer": answer.strip(),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def attach_evidence(
        self,
        work_unit_id: str,
        run_id: str,
        kind: str,
        uri: str,
        content_hash: str,
        *,
        content_base64: str | None = None,
        byte_count: int | None = None,
        lease_token: str | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``evidence/attach`` - ``POST /v1/commands/evidence/attach`` (``http.ts:422-446``).

        Closes GAP-EVIDENCE: many artefacts per run, one per ``kind`` per attempt.
        Sending ``content_base64`` is what makes the hash checkable - canonical
        recomputes SHA-256 and refuses a mismatch; omitting it records an unverified
        claim, never a verified one.
        """
        self._require_kind(kind, EVIDENCE_KINDS, "evidence/attach", "http.ts:436")
        self._require_hash(content_hash, "evidence/attach")
        if not (uri or "").strip():
            raise InvalidEvidence("evidence uri is required (http.ts:437)")
        if content_base64 is not None and byte_count is None:
            # canonical records `bytes` separately; deriving it here would be a
            # guess about the encoding, so the caller must state it.
            raise InvalidEvidence("byte_count is required when content_base64 is supplied")
        return self._execute(
            "evidence/attach",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                "runId": run_id,
                "kind": kind,
                "uri": uri.strip(),
                "contentHash": content_hash.lower(),
                **({} if content_base64 is None else {"contentBase64": content_base64}),
                **({} if byte_count is None else {"bytes": byte_count}),
                **({} if lease_token is None else {"leaseToken": lease_token}),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def reserve_budget(
        self,
        *,
        work_unit_id: str,
        window_seconds: int,
        units: int,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``budget/reserve`` - ``POST /v1/commands/budget/reserve`` (``http.ts:447-457``).

        Reserves spend inside a rolling window so canonical can see it before it is
        spent. The receipt carries ``reservationId`` and ``remainingUnits``.
        """
        if int(window_seconds) < 1:
            raise ValueError("windowSeconds must be >= 1 (http.ts:452)")
        if int(units) < 0:
            raise ValueError("units must be >= 0 (http.ts:453)")
        return self._execute(
            "budget/reserve",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                "windowSeconds": int(window_seconds),
                "units": int(units),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    # -- run lifecycle (header honoured, not required) -----------------------------

    def report_run_start(
        self,
        work_unit_id: str,
        *,
        lease_token: str | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``run/start`` - ``POST /v1/commands/run/start`` (``http.ts:262-277``).

        ``leaseToken`` is optional *here*: a ``QUEUED`` unit has no lease, and a
        ``LEASED`` one refuses a start without the token. The receipt carries
        ``runId``, so ``receipt.run_id`` is the run to complete or fail -
        ``receipt.command_id`` is the same id by convention (GAP-RUNID).
        """
        return self._execute(
            "run/start",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                **({} if lease_token is None else {"leaseToken": lease_token}),
                **({} if correlation_id is None else {"correlationId": correlation_id}),
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    def report_unit_succeeded(
        self,
        *,
        work_unit_id: str,
        run_id: str,
        artifact_kind: str,
        artifact_uri: str,
        artifact_hash: str,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """``run/complete`` - ``POST /v1/commands/run/complete`` (``http.ts:278-291``).

        Sets the run SUCCEEDED and the unit AWAITING_REVIEW. The inline evidence is
        the legacy kind set and is capped at one row per completion, so a run's
        other artefacts belong on :meth:`attach_evidence`.
        """
        self._require_kind(artifact_kind, RUN_COMPLETE_EVIDENCE_KINDS, "run/complete", "http.ts:286")
        self._require_hash(artifact_hash, "run/complete")
        if not (artifact_uri or "").strip():
            raise InvalidEvidence("artifact uri is required (service.ts:47)")
        return self._execute(
            "run/complete",
            {
                "organisationId": self._organisation_id,
                "workUnitId": work_unit_id,
                "runId": run_id,
                "evidence": {
                    "kind": artifact_kind,
                    "uri": artifact_uri.strip(),
                    "contentHash": artifact_hash.lower(),
                },
            },
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    # -- outcome router ------------------------------------------------------------

    def report_unit_outcome(
        self,
        outcome: str,
        *,
        work_unit_id: str,
        run_id: str | None = None,
        lease_token: str | None = None,
        question: str | None = None,
        reason: str | None = None,
        artifact_kind: str | None = None,
        artifact_uri: str | None = None,
        artifact_hash: str | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        """Route a GAOT outcome to the one canonical command that can record it.

        ``completed_unaided`` -> ``run/complete``; refusals, timeouts, boundary
        stops and provider faults -> ``run/fail`` with the mapped outcome/reason;
        ``escalated*`` -> ``escalation/open`` (a stop that waits, not a failure).

        Anything else raises :class:`UnmappableOutcome` and writes nothing - a
        terminal run must never be rewritten and a pass must never be forged.
        """
        mapping = OUTCOME_MAP.get(outcome)
        if mapping is None:
            detail = UNMAPPABLE_OUTCOMES.get(
                outcome, "not in the GAOT outcome vocabulary this adapter maps"
            )
            raise UnmappableOutcome(outcome, detail)
        if mapping.requires_run and not run_id:
            raise UnmappableOutcome(
                outcome,
                f"{mapping.command} needs the runId (GAP-RUNID: only run/start returns it)",
            )

        if mapping.command == "run/complete":
            if not (artifact_kind and artifact_uri and artifact_hash):
                raise UnmappableOutcome(
                    outcome, "run/complete needs kind, uri and contentHash for the evidence row"
                )
            return self.report_unit_succeeded(
                work_unit_id=work_unit_id,
                run_id=run_id or "",
                artifact_kind=artifact_kind,
                artifact_uri=artifact_uri,
                artifact_hash=artifact_hash,
                idempotency_key=idempotency_key,
                attempts=attempts,
            )
        if mapping.command == "escalation/open":
            if not (question or "").strip():
                raise UnmappableOutcome(
                    outcome, "escalation/open needs the question the worker stopped to ask"
                )
            return self.open_escalation(
                work_unit_id=work_unit_id,
                run_id=run_id or "",
                question=question or "",
                lease_token=lease_token,
                correlation_id=correlation_id,
                idempotency_key=idempotency_key,
                attempts=attempts,
            )
        return self.fail_run(
            work_unit_id=work_unit_id,
            run_id=run_id or "",
            outcome=mapping.failure_outcome or "FAILED",
            reason_code=mapping.reason_code or "harness_halted",
            reason=reason or f"{outcome}: reported by the harness",
            lease_token=lease_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            attempts=attempts,
        )

    # -- compatibility alias -------------------------------------------------------

    def post_escalation_question(
        self,
        work_unit_id: str,
        run_id: str,
        question: str,
        *,
        lease_token: str | None = None,
        idempotency_key: str | None = None,
    ) -> CommandReceipt:
        """Old name for :meth:`open_escalation`; kept so callers do not fork the shape."""
        return self.open_escalation(
            work_unit_id=work_unit_id,
            run_id=run_id,
            question=question,
            lease_token=lease_token,
            idempotency_key=idempotency_key,
        )

    # -- proven reads -------------------------------------------------------------

    def health(self) -> Mapping[str, Any]:
        """``GET /v1/health`` (``http.ts:47``)."""
        return self._read("/v1/health")

    def list_work_units(self) -> list[Mapping[str, Any]]:
        """``GET /v1/companies/{id}/work-units`` (``http.ts:57``).

        A projection read only. With GAP-READ-FILTER still open there is no
        server-side ``workUnitId`` filter on any list route, so callers filter here.
        """
        return self._list(f"/v1/companies/{self._organisation_id}/work-units")

    def list_evidence(self) -> list[Mapping[str, Any]]:
        """``GET /v1/companies/{id}/evidence`` (``http.ts:61``). Client-side filter only."""
        return self._list(f"/v1/companies/{self._organisation_id}/evidence")

    # -- plumbing -----------------------------------------------------------------

    def _execute(
        self,
        command: str,
        body: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        attempts: int = 1,
    ) -> CommandReceipt:
        path = COMMAND_PATHS[command]  # KeyError is a programming error, never a fallback
        if attempts < 1:
            raise ValueError("attempts must be >= 1")
        # One key per logical operation: every attempt of this call carries it, so a
        # retry replays canonically instead of double-effecting (http.ts:485-520).
        key = idempotency_key or _new_idempotency_key()
        response = self._send("POST", path, body, key, attempts)
        self._raise_for_status(response, command)
        return _receipt(response.body, command)

    def _send(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None,
        key: str | None,
        attempts: int,
    ) -> TransportResponse:
        """Send, retrying only a transport outage - never a canonical decision."""
        last: CanonicalUnavailable | None = None
        for _ in range(attempts):
            try:
                return self._transport.request(method, path, body, idempotency_key=key)
            except CanonicalUnavailable as error:
                last = error
        assert last is not None  # attempts >= 1, so the loop ran
        raise last

    def _list(self, path: str) -> list[Mapping[str, Any]]:
        body = self._read(path)
        if not isinstance(body, list):
            raise CanonicalProtocolError(f"{path} did not return an array")
        return body

    def _read(self, path: str) -> Any:
        response = self._transport.request("GET", path, None)
        self._raise_for_status(response, f"GET {path}")
        return response.body

    @staticmethod
    def _require_kind(kind: str, allowed: frozenset[str], command: str, where: str) -> None:
        if kind not in allowed:
            raise InvalidEvidence(
                f"evidence kind {kind!r} is not one of {sorted(allowed)} ({command}, {where})"
            )

    @staticmethod
    def _require_hash(content_hash: str, command: str) -> None:
        if not _SHA256_HEX.match(content_hash or ""):
            raise InvalidEvidence(
                f"{command}: contentHash must be a 64-character SHA-256 hex digest (service.ts:48)"
            )

    @staticmethod
    def _raise_for_status(response: TransportResponse, command: str) -> None:
        status = response.status
        if 200 <= status < 300:
            return
        body = response.body if isinstance(response.body, Mapping) else {}
        # Preserve exactly what canonical said: status, error, reason.
        error = str(body.get("error", "unknown_error"))
        raw_reason = body.get("reason")
        reason = str(raw_reason) if raw_reason is not None else None
        if status in (400, 403, 409):
            raise CanonicalRejected(status, error, reason, command)
        if status == 401:
            raise AdapterAuthError(f"{command}: {error} (http.ts:41,226)")
        if status == 503:
            raise CanonicalUnavailable(f"{command}: {error}")
        raise CanonicalUnavailable(f"{command}: unexpected status {status} {error}")


def _new_idempotency_key() -> str:
    """A fresh key for one logical operation. Callers may supply their own."""
    return uuid.uuid4().hex
