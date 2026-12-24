"""Run lifecycle as a state machine (PRD §5 contract rule 5).

The kernel blocks for ``--escalation-wait`` (default 1800 s) *inside* the process that
would have to serve the answer, so an escalation must never be modelled as "the request
is still open". It is a state, it is derived from kernel artefacts on every read (no
second source of truth), and it says what the operator has to do next.

States
------
``unknown``                  no run directory and no job record.
``starting``                 job launched, no ledger yet.
``dispatching``              kernel alive, no escalation open.
``awaiting_escalation``      at least one open question: an answer is required. The
                             kernel may still be running (parked on the question) or may
                             have finished the run; ``runEndPresent`` says which.
``answered_awaiting_resume`` an answer is recorded and the run has no ``run/end``;
                             nothing continues until ``POST /v1/runs/{id}/resume``.
``resuming``                 a resume dispatch is in flight.
``finished``                 ``run/end`` present and no open question.
``incomplete``               no ``run/end``, job exited, no escalation outstanding.
``failed``                   the kernel could not be started.

Transitions (see ``TRANSITIONS``; asserted against reality by the test suite)::

    unknown                  -> starting | failed | awaiting_escalation
    starting                 -> dispatching | awaiting_escalation | finished | incomplete | failed
    dispatching              -> awaiting_escalation | finished | incomplete | failed
    awaiting_escalation      -> answered_awaiting_resume | finished | incomplete | dispatching
    answered_awaiting_resume -> resuming | awaiting_escalation | finished | incomplete
    resuming                 -> dispatching | awaiting_escalation | answered_awaiting_resume
                                | finished | incomplete | failed
    incomplete               -> resuming | awaiting_escalation | answered_awaiting_resume | finished
    finished                 -> finished          (terminal; a resume is refused)
    failed                   -> starting          (a new dispatch is the remedy)

Two transitions are deliberately refused rather than implied:

* ``awaiting_escalation -> resuming`` is never taken. Answering is not resuming, and a
  resume with an unanswered question would park the same unit again.
* ``finished -> resuming`` is never taken. The kernel refuses to resume a run that
  recorded ``run/end`` (``durability.ResumeIndex.verify_resumable``), so the service
  reports the answer as recorded and the run as closed instead of pretending otherwise.
"""

from __future__ import annotations

import time

from .config import Settings
from .escalations import answered_questions, open_questions
from .kernel import read_job
from .runs import LedgerView, run_status

STATE_UNKNOWN = "unknown"
STATE_STARTING = "starting"
STATE_DISPATCHING = "dispatching"
STATE_AWAITING_ESCALATION = "awaiting_escalation"
STATE_ANSWERED_AWAITING_RESUME = "answered_awaiting_resume"
STATE_RESUMING = "resuming"
STATE_FINISHED = "finished"
STATE_INCOMPLETE = "incomplete"
STATE_FAILED = "failed"

STATES = (
    STATE_UNKNOWN,
    STATE_STARTING,
    STATE_DISPATCHING,
    STATE_AWAITING_ESCALATION,
    STATE_ANSWERED_AWAITING_RESUME,
    STATE_RESUMING,
    STATE_FINISHED,
    STATE_INCOMPLETE,
    STATE_FAILED,
)

TRANSITIONS: dict[str, tuple[str, ...]] = {
    STATE_UNKNOWN: (STATE_STARTING, STATE_FAILED, STATE_AWAITING_ESCALATION),
    STATE_STARTING: (STATE_DISPATCHING, STATE_AWAITING_ESCALATION, STATE_FINISHED,
                     STATE_INCOMPLETE, STATE_FAILED),
    STATE_DISPATCHING: (STATE_AWAITING_ESCALATION, STATE_FINISHED, STATE_INCOMPLETE,
                        STATE_FAILED),
    STATE_AWAITING_ESCALATION: (STATE_ANSWERED_AWAITING_RESUME, STATE_FINISHED,
                                STATE_INCOMPLETE, STATE_DISPATCHING),
    STATE_ANSWERED_AWAITING_RESUME: (STATE_RESUMING, STATE_AWAITING_ESCALATION,
                                     STATE_FINISHED, STATE_INCOMPLETE),
    STATE_RESUMING: (STATE_DISPATCHING, STATE_AWAITING_ESCALATION,
                     STATE_ANSWERED_AWAITING_RESUME, STATE_FINISHED, STATE_INCOMPLETE,
                     STATE_FAILED),
    STATE_INCOMPLETE: (STATE_RESUMING, STATE_AWAITING_ESCALATION,
                       STATE_ANSWERED_AWAITING_RESUME, STATE_FINISHED),
    STATE_FINISHED: (STATE_FINISHED,),
    STATE_FAILED: (STATE_STARTING,),
}

# A run in one of these states needs an answer before anything else may happen.
ESCALATION_STATES = (STATE_AWAITING_ESCALATION,)
# States in which POST /v1/runs can stop watching: the run has reached a decision point.
DECISION_STATES = (STATE_AWAITING_ESCALATION, STATE_ANSWERED_AWAITING_RESUME,
                   STATE_FINISHED, STATE_INCOMPLETE, STATE_FAILED)
# A run that is still going to change state on its own.
LIVE_STATES = (STATE_STARTING, STATE_DISPATCHING, STATE_RESUMING)


def _resume_block(state: str, run_end_present: bool, pending_ids: list[str]) -> dict:
    if state == STATE_AWAITING_ESCALATION:
        reason = ("an escalation is open; answer it before resuming, or the same unit "
                  "will park on the same question again")
        if run_end_present:
            reason += (". Note: the kernel already recorded run/end for this run, so it "
                       "will refuse a resume even after the answer — the answer is still "
                       "recorded for the next dispatch of that work unit")
        return {
            "allowed": False,
            "code": "escalation_unanswered",
            "reason": reason,
            "runEndPresent": run_end_present,
            "blockingEscalationIds": pending_ids,
            "answerEndpoints": [f"/v1/inbox/{escalation_id}/answer"
                                for escalation_id in pending_ids],
        }
    if run_end_present:
        return {
            "allowed": False,
            "code": "run_closed",
            "reason": "the kernel recorded run/end, and it refuses to resume a run that "
                      "already ended; the answer stays recorded in the inbox for the next "
                      "dispatch of that work unit",
        }
    if state in LIVE_STATES:
        return {
            "allowed": False,
            "code": "run_in_progress",
            "reason": "this run is still dispatching",
        }
    if state == STATE_ANSWERED_AWAITING_RESUME:
        return {
            "allowed": True,
            "code": "answer_recorded",
            "reason": "an answer is recorded and run/end is absent; resume is the explicit "
                      "next step",
        }
    if state == STATE_FAILED:
        return {
            "allowed": False,
            "code": "run_not_started",
            "reason": "the kernel never started for this run id; start a new run",
        }
    if state == STATE_UNKNOWN:
        return {"allowed": False, "code": "run_not_found", "reason": "no run to resume"}
    return {
        "allowed": True,
        "code": "incomplete",
        "reason": "no run/end and no open escalation; resumable while the manifest "
                  "fingerprint still matches",
    }


def _next_action(state: str, run_id: str, pending_ids: list[str]) -> dict | None:
    if state == STATE_AWAITING_ESCALATION:
        first = pending_ids[0] if pending_ids else None
        return {
            "action": "answer_escalation",
            "endpoint": f"/v1/inbox/{first}/answer" if first else None,
            "detail": "answering records the answer; it does not resume the run",
        }
    if state == STATE_ANSWERED_AWAITING_RESUME:
        return {
            "action": "resume_run",
            "endpoint": f"POST /v1/runs/{run_id}/resume",
            "detail": "explicit resume; the service never resumes on answer",
        }
    if state in LIVE_STATES:
        return {
            "action": "poll",
            "endpoint": f"GET /v1/runs/{run_id}",
            "detail": "the kernel is still dispatching",
        }
    return None


def run_state(settings: Settings, run_id: str) -> dict:
    """Project one run's lifecycle state from kernel artefacts. Read-only."""
    status, job = run_status(settings, run_id)
    job = job or {}
    running = job.get("status") == "running"

    run_dir = settings.runs_dir / run_id
    view = LedgerView(settings, run_id)
    report = view.report if (run_dir / "ledger.jsonl").is_file() else None
    run_end_present = bool(report and report["runEndPresent"])

    pending = open_questions(settings, run_id)
    answered = answered_questions(settings, run_id)
    pending_ids = [item["escalationId"] for item in pending if item.get("escalationId")]
    answered_ids = [item["escalationId"] for item in answered if item.get("escalationId")]

    if job.get("status") == "failed_to_start":
        state = STATE_FAILED
    elif pending:
        # An open question is the state, whether or not the kernel recorded run/end:
        # someone has to answer before this run can go anywhere.
        state = STATE_AWAITING_ESCALATION
    elif run_end_present:
        state = STATE_FINISHED
    elif answered:
        state = STATE_RESUMING if (running and job.get("resume")) else STATE_ANSWERED_AWAITING_RESUME
    elif running:
        state = STATE_RESUMING if job.get("resume") else STATE_DISPATCHING
    elif run_dir.is_dir() and report is not None and report["entries"]:
        state = STATE_INCOMPLETE
    elif run_dir.is_dir() or job:
        state = STATE_STARTING
    else:
        state = STATE_UNKNOWN

    return {
        "runId": run_id,
        "state": state,
        "status": status,
        "runEndPresent": run_end_present,
        "escalations": {"pending": pending, "answered": answered},
        "pendingEscalationIds": pending_ids,
        "answeredEscalationIds": answered_ids,
        "resume": _resume_block(state, run_end_present, pending_ids),
        "nextAction": _next_action(state, run_id, pending_ids),
        "transitionsFrom": list(TRANSITIONS.get(state, ())),
        "job": {
            "status": job.get("status"),
            "pid": job.get("pid"),
            "resume": bool(job.get("resume")),
            "returnCode": job.get("returnCode"),
            "escalationWait": (job.get("escalationWait") or {}).get("effective")
            if isinstance(job.get("escalationWait"), dict) else None,
        },
    }


def wait_for_state(settings: Settings, run_id: str, stop_states, timeout_s: float,
                   interval_s: float = 0.25) -> dict:
    """Poll until the run reaches one of ``stop_states`` or the window closes.

    The window is the caller's patience, not the kernel's escalation wait: it is bounded
    by ``Settings.max_await_state_s`` where it is used by ``POST /v1/runs``. A read is
    always taken first, so ``timeout_s=0`` returns the state right now.
    """
    stop = set(stop_states)
    deadline = time.monotonic() + max(0.0, float(timeout_s))
    while True:
        state = run_state(settings, run_id)
        if state["state"] in stop:
            return state
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return state
        time.sleep(min(interval_s, remaining))
