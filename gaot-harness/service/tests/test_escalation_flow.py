"""F2 — an escalation is a state, answered out of process, with a real id.

Contract under test (PRD §5 rule 5):

* a run that escalates answers ``202 {state: "awaiting_escalation", escalationId}`` and
  the request returns in seconds — never on the kernel's ``--escalation-wait`` clock;
* the escalation id is derived from ``(run_id, work_unit)``: constructible, reversible,
  collision-free;
* answering an unknown id is a 404, and answering an already-answered one is a 409;
* answering a real id records the answer through the kernel CLI and records *only*
  that — the run is not resumed;
* resuming is a separate explicit call, refused while the question is open;
* the inbox lists pending items with their derived ids.

No test may sleep for the kernel's 1800 s escalation wait; the stub kernel refuses any
``--escalation-wait`` above 120 s, so a regression fails fast instead of hanging.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from service import escalations, kernel, lifecycle
from service.app import create_app
from service.config import Settings
from service.tests.support import write_anchor
from service.tests.escalation_fixtures import (
    AUTH,
    CONFIRMED_ID,
    KERNEL_DEFAULT_ESCALATION_WAIT,
    TOKEN,
    WORK_UNIT,
    ledger_kinds,
    settings_for,
    stub_argv,
    stub_questions,
)

# Generous compared with a sub-second park, and two orders of magnitude below the
# kernel's 1800 s block. A test that trips this is the defect, not a slow machine.
PROMPT_LIMIT_S = 20.0


def poll(predicate, timeout: float = 30.0, interval: float = 0.2):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            value = predicate()
        except Exception:                      # a half-written file is "not yet"
            value = None
        if value:
            return value
        time.sleep(interval)
    return None


class _StubKernelCase(unittest.TestCase):
    """One throwaway kernel tree, one app, one run per test."""

    stub_mode = "park"
    settings_overrides: dict = {}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="f2-escalation-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = settings_for(self.tmp, stub_mode=self.stub_mode,
                                     **self.settings_overrides)
        self.client = TestClient(create_app(self.settings))

    def start_run(self, await_state: float = 20.0, **extra) -> tuple[object, float, dict]:
        """POST /v1/runs and return (response, elapsed seconds, request body)."""
        body = {"workUnitIds": [CONFIRMED_ID], "awaitState": await_state}
        body.update(extra)
        started = time.perf_counter()
        response = self.client.post("/v1/runs", headers={**AUTH,
                                                        "Idempotency-Key": self.idempotency_key()},
                                    json=body)
        elapsed = time.perf_counter() - started
        return response, elapsed, body

    def idempotency_key(self) -> str:
        return f"f2-{self.id()}-{time.perf_counter_ns()}"

    def escalation_id(self, run_id: str) -> str:
        return escalations.make_escalation_id(run_id, WORK_UNIT)


# --------------------------------------------------------------------------- id contract


class EscalationIdentityTests(unittest.TestCase):
    """The id must be constructible from a run and a work unit — the file name is not."""

    def test_id_round_trips_and_is_collision_free(self):
        pairs = [
            ("GAOT-1_RUN_001", "WU-01"),
            ("A_B", "C"),
            ("A", "B_C"),
            ("run.with.dots", "WU-9_x"),
            ("RUN-2026.10.26_01", "WU-1_2-3"),
        ]
        seen = {}
        for run_id, unit_id in pairs:
            value = escalations.make_escalation_id(run_id, unit_id)
            self.assertEqual(escalations.parse_escalation_id(value), (run_id, unit_id))
            self.assertNotIn(value, seen, "two pairs produced the same escalation id")
            seen[value] = (run_id, unit_id)
        # The two pairs whose kernel file name is identical must still have distinct ids.
        self.assertNotEqual(
            escalations.make_escalation_id("A_B", "C"),
            escalations.make_escalation_id("A", "B_C"),
        )
        # A second separator cannot smuggle a different pair past the parser: the tail
        # is not a valid work unit id, so the id is refused rather than reinterpreted.
        with self.assertRaises(escalations.InboxError):
            escalations.parse_escalation_id("RUN-1~WU-1~WU-2")
        # Both parts are validated against the id alphabet, so an id that encodes a part
        # the kernel could never name is refused instead of being looked up.
        with self.assertRaises(escalations.InboxError):
            escalations.parse_escalation_id("RUN%25_x~WU-1")

    def test_the_derived_id_survives_a_file_name_that_cannot_be_split(self):
        tmp = Path(tempfile.mkdtemp(prefix="f2-id-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        settings = Settings(token=TOKEN, kernel_dir=tmp / "kernel", state_dir=tmp / "state",
                            manifest_root=tmp)
        open_dir = escalations.open_dir(settings)
        open_dir.mkdir(parents=True, exist_ok=True)
        # run "A_B", work unit "C" — the kernel names it QUESTION_A_B_C.md
        (open_dir / "QUESTION_A_B_C.md").write_text(
            "# C needs a decision\n\n- **run**: `A_B`\n- **role**: `r`\n"
            "- **raised**: 2026-10-26 12:00:00 UTC\n\n## Question\n\nWhich one?\n",
            encoding="utf-8")

        found = escalations.resolve(settings, escalations.make_escalation_id("A_B", "C"))
        self.assertEqual(found.name, "QUESTION_A_B_C.md")
        # The other pair whose file name is the *same* string resolves to the same file,
        # so the identity is verified from the file's contents instead of its name.
        with self.assertRaises(escalations.InboxError) as caught:
            escalations.resolve(settings, escalations.make_escalation_id("A", "B_C"))
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.code, "inbox_filename_collision")
        self.assertEqual(caught.exception.extra["requested"],
                         {"runId": "A", "workUnitId": "B_C"})
        self.assertEqual(caught.exception.extra["found"], {"runId": "A_B", "workUnitId": "C"})

    def test_malformed_ids_are_refused_with_400(self):
        for raw in ("WU-01", "~WU-01", "RUN-1~", "bad id~WU-01"):
            with self.assertRaises(escalations.InboxError) as caught:
                escalations.parse_escalation_id(raw)
            self.assertEqual(caught.exception.status, 400, raw)
            self.assertEqual(caught.exception.code, "invalid_escalation_id")

    def test_state_machine_is_closed_and_documented(self):
        self.assertEqual(set(lifecycle.TRANSITIONS), set(lifecycle.STATES))
        for source, targets in lifecycle.TRANSITIONS.items():
            for target in targets:
                self.assertIn(target, lifecycle.STATES, f"{source} -> {target}")
        # The two transitions the design refuses on purpose.
        self.assertNotIn(lifecycle.STATE_RESUMING, lifecycle.TRANSITIONS[
            lifecycle.STATE_AWAITING_ESCALATION])
        self.assertNotIn(lifecycle.STATE_RESUMING, lifecycle.TRANSITIONS[
            lifecycle.STATE_FINISHED])


# --------------------------------------------------------------------------- 202 + ids


class EscalatingRunTests(_StubKernelCase):
    """A parked escalation is answered with a state, not by holding the connection."""

    def test_escalating_run_returns_202_promptly(self):
        response, elapsed, _body = self.start_run()
        self.assertEqual(response.status_code, 202, response.text)
        body = response.json()
        run_id = body["runId"]

        self.assertEqual(body["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertEqual(body["escalationId"], self.escalation_id(run_id))
        self.assertEqual(body["escalationIds"], [self.escalation_id(run_id)])
        self.assertEqual(body["nextAction"]["action"], "answer_escalation")
        self.assertFalse(body["resume"]["allowed"])
        self.assertEqual(body["resume"]["code"], "escalation_unanswered")

        # Promptly: bounded by the service's own await window, not by the kernel's wait.
        self.assertLess(elapsed, PROMPT_LIMIT_S,
                        f"POST /v1/runs held the request for {elapsed:.1f}s")
        self.assertLess(elapsed, KERNEL_DEFAULT_ESCALATION_WAIT / 60)

        # The kernel was never granted a blocking wait: 0 parks it at once.
        self.assertEqual(body["escalationWait"]["effective"], 0)
        self.assertEqual(stub_argv(self.settings, run_id)["escalationWait"], 0)
        self.assertLess(stub_argv(self.settings, run_id)["escalationWait"], 120)

        # The question really exists, in the kernel's own inbox, with the derived id.
        names = [path.name for path in stub_questions(self.settings)]
        self.assertEqual(names, [f"QUESTION_{run_id}_{WORK_UNIT}.md"])

    def test_inbox_lists_pending_items_with_derived_ids(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]

        inbox = self.client.get("/v1/inbox", headers=AUTH)
        self.assertEqual(inbox.status_code, 200)
        body = inbox.json()
        self.assertEqual(body["pending"], 1)
        self.assertEqual(body["pendingEscalationIds"], [self.escalation_id(run_id)])
        self.assertEqual(body["idForm"], "<runId>~<workUnitId>")

        item = body["items"][0]
        self.assertEqual(item["escalationId"], self.escalation_id(run_id))
        self.assertEqual(item["runId"], run_id)
        self.assertEqual(item["workUnitId"], WORK_UNIT)
        self.assertEqual(item["state"], "open")
        self.assertEqual(item["answerUrl"], f"/v1/inbox/{item['escalationId']}/answer")

        # The same id also reaches the run projection, so a client never has to guess.
        run = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(run["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertEqual(run["pendingEscalationIds"], [self.escalation_id(run_id)])
        self.assertEqual(run["escalations"]["pending"][0]["escalationId"],
                         self.escalation_id(run_id))

    def test_answering_an_unknown_id_is_404(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]

        unknown = escalations.make_escalation_id(run_id, "WU-NOT-REAL")
        answer = self.client.post(f"/v1/inbox/{unknown}/answer", headers=AUTH,
                                  json={"answer": "yes"})
        self.assertEqual(answer.status_code, 404, answer.text)
        self.assertEqual(answer.json()["error"], "escalation_not_found")
        self.assertEqual(answer.json()["escalationId"], unknown)
        # The failure still names the run and unit it decoded, and mutates nothing.
        self.assertEqual(answer.json()["runId"], run_id)

        # A deprecated file-name alias for a question that does not exist is a 404 too.
        legacy = self.client.post(f"/v1/inbox/QUESTION_{run_id}_WU-NOT-REAL/answer",
                                  headers=AUTH, json={"answer": "yes"})
        self.assertEqual(legacy.status_code, 404)
        self.assertEqual(legacy.json()["error"], "escalation_not_found")

    def test_answering_a_real_id_records_the_answer_and_does_not_resume(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]
        escalation_id = self.escalation_id(run_id)

        before = ledger_kinds(self.settings, run_id)
        job_before = json.loads((self.settings.jobs_dir / run_id / "job.json")
                                .read_text(encoding="utf-8"))["startedAt"]

        answer = self.client.post(f"/v1/inbox/{escalation_id}/answer", headers=AUTH, json={
            "answer": "Exclude it.", "answeredBy": "guardian",
            "rationale": "the inventory is already public",
        })
        self.assertEqual(answer.status_code, 200, answer.text)
        body = answer.json()
        self.assertEqual(body["runId"], run_id)
        self.assertEqual(body["escalationId"], escalation_id)
        self.assertEqual(body["state"], "answered")
        self.assertEqual(body["nextAction"]["action"], "resume_run")
        self.assertEqual(body["nextAction"]["endpoint"], f"POST /v1/runs/{run_id}/resume")

        # The kernel moved the file and kept the answerer and rationale in the reply.
        moved = self.settings.kernel_dir / "inbox" / "answered" / \
            f"QUESTION_{run_id}_{WORK_UNIT}.md"
        self.assertTrue(moved.is_file())
        text = moved.read_text(encoding="utf-8")
        self.assertIn("Exclude it.", text)
        self.assertIn("Answered by: guardian", text)
        self.assertIn("Rationale: the inventory is already public", text)

        # Answering is not resuming: no new ledger entry, no new dispatch.
        self.assertEqual(ledger_kinds(self.settings, run_id), before)
        job_after = json.loads((self.settings.jobs_dir / run_id / "job.json")
                               .read_text(encoding="utf-8"))["startedAt"]
        self.assertEqual(job_after, job_before)
        self.assertIn(body["runState"],
                      (lifecycle.STATE_FINISHED, lifecycle.STATE_ANSWERED_AWAITING_RESUME))

        # It left the pending queue and is visible as answered-not-yet-consumed.
        inbox = self.client.get("/v1/inbox", headers=AUTH).json()
        self.assertEqual(inbox["pending"], 0)
        self.assertEqual(inbox["items"], [])
        self.assertEqual(inbox["answeredPendingRead"], 1)

        # A second answer is not "not found" — it is already answered.
        again = self.client.post(f"/v1/inbox/{escalation_id}/answer", headers=AUTH,
                                 json={"answer": "again"})
        self.assertEqual(again.status_code, 409, again.text)
        self.assertEqual(again.json()["error"], "escalation_already_answered")

    def test_the_kernels_1800s_wait_cannot_be_requested(self):
        response = self.client.post("/v1/runs", headers={**AUTH,
                                                        "Idempotency-Key": self.idempotency_key()},
                                    json={"workUnitIds": [CONFIRMED_ID],
                                          "escalationWait": KERNEL_DEFAULT_ESCALATION_WAIT})
        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(response.json()["error"], "escalation_wait_out_of_range")
        self.assertIsNone(response.json()["runId"])
        self.assertEqual(response.json()["escalationWait"]["ceiling"], 60)

        # And the refusal happened before a run directory was created.
        self.assertFalse((self.settings.jobs_dir).exists() and
                         any(self.settings.jobs_dir.iterdir()))

    def test_a_run_closed_while_parked_reports_it_and_refuses_resume(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]
        poll(lambda: "run/end" in ledger_kinds(self.settings, run_id), timeout=30)

        run = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(run["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertTrue(run["runEndPresent"])
        self.assertFalse(run["resume"]["allowed"])
        # The question is the blocking reason; the closure is stated, not hidden.
        self.assertEqual(run["resume"]["code"], "escalation_unanswered")
        self.assertTrue(run["resume"]["runEndPresent"])
        self.assertIn("already recorded run/end", run["resume"]["reason"])

        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 409)
        self.assertEqual(resume.json()["error"], "escalation_unanswered")


# --------------------------------------------------------------------------- resume


class ResumeAfterAnswerTests(_StubKernelCase):
    """Answer, then resume explicitly: the only path that continues a parked run."""

    stub_mode = "open"          # parked without run/end: resumable, as the kernel decides

    def test_resume_is_refused_while_the_question_is_open(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]
        poll(lambda: any("unit/outcome" in kind for kind in ledger_kinds(self.settings, run_id)))

        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 409, resume.text)
        self.assertEqual(resume.json()["error"], "escalation_unanswered")
        self.assertEqual(resume.json()["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertEqual(resume.json()["pendingEscalationIds"], [self.escalation_id(run_id)])
        # Nothing was dispatched by the refusal.
        self.assertNotIn("run/end", ledger_kinds(self.settings, run_id))

    def test_answer_then_resume_consumes_the_answer(self):
        response, _elapsed, _body = self.start_run()
        run_id = response.json()["runId"]
        poll(lambda: "unit/outcome" in ledger_kinds(self.settings, run_id), timeout=30)

        run = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(run["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertFalse(run["runEndPresent"])

        answer = self.client.post(f"/v1/inbox/{self.escalation_id(run_id)}/answer",
                                  headers=AUTH, json={"answer": "Include it."})
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertEqual(answer.json()["runState"],
                         lifecycle.STATE_ANSWERED_AWAITING_RESUME)
        self.assertTrue(answer.json()["resume"]["allowed"])
        self.assertEqual(answer.json()["resume"]["code"], "answer_recorded")

        write_anchor(self.settings, run_id, self.settings.kernel_dir / "runs" / run_id)
        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 200, resume.text)
        self.assertTrue(resume.json()["resumed"])

        self.assertTrue(poll(lambda: "run/end" in ledger_kinds(self.settings, run_id),
                             timeout=60), "the resumed run never recorded run/end")
        kinds = ledger_kinds(self.settings, run_id)
        # First dispatch parked the unit; the explicit resume dispatched it again and the
        # recorded answer resolved it. Two dispatches, one run/end.
        self.assertEqual(kinds, ["run/start", "unit/start", "unit/outcome",
                                 "unit/start", "unit/outcome", "run/end"])

        ledger = (self.settings.kernel_dir / "runs" / run_id / "ledger.jsonl")
        outcomes = [json.loads(line)["payload"]["outcome"] for line
                    in ledger.read_text(encoding="utf-8").splitlines()
                    if json.loads(line)["kind"] == "unit/outcome"]
        self.assertEqual(outcomes, ["escalated_unanswered", "escalated_and_resolved"])

        # The kernel consumed the answer into closed/ — the inbox is not left pending.
        self.assertEqual(stub_questions(self.settings, "answered"), [])
        self.assertEqual([p.name for p in stub_questions(self.settings, "closed")],
                         [f"QUESTION_{run_id}_{WORK_UNIT}.md"])

        final = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(final["state"], lifecycle.STATE_FINISHED)
        self.assertEqual(final["pendingEscalationIds"], [])


# --------------------------------------------------------------------------- one worker


class AnswerWhileTheKernelIsBlockedTests(_StubKernelCase):
    """The self-deadlock case: the kernel is still parked when the answer arrives.

    This is the defect in its original form — one process blocked waiting for an answer
    that only this process can serve. The answer must be served *and* leave the run to
    its explicit resume, inside the window the kernel is holding.
    """

    # The service may grant a longer park if the caller asks (up to max_escalation_wait_s).
    # 15 s is enough for the child to still be blocked when the answer lands.
    settings_overrides = {"escalation_wait_s": 15}

    def test_the_answer_is_served_while_the_kernel_is_parked(self):
        response, elapsed, _body = self.start_run()
        self.assertEqual(response.status_code, 202, response.text)
        run_id = response.json()["runId"]
        self.assertLess(elapsed, PROMPT_LIMIT_S)
        self.assertEqual(stub_argv(self.settings, run_id)["escalationWait"], 15)

        # The kernel is parked on the question right now: the unit has started, has no
        # outcome yet, and the run has not ended.
        self.assertEqual(ledger_kinds(self.settings, run_id), ["run/start", "unit/start"])
        self.assertEqual((kernel.job_status(self.settings, run_id) or {}).get("status"),
                         "running")

        # The answer is served by this process while that process is blocked on it.
        answered = time.perf_counter()
        answer = self.client.post(f"/v1/inbox/{self.escalation_id(run_id)}/answer",
                                  headers=AUTH, json={"answer": "Include it."})
        answer_elapsed = time.perf_counter() - answered
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertLess(answer_elapsed, 8.0,
                        "the answer waited on the kernel instead of being served by it")

        # The state moves on the answer alone, while the kernel is still parked: the run
        # now needs an explicit resume, not another answer.
        self.assertEqual(answer.json()["runState"],
                         lifecycle.STATE_ANSWERED_AWAITING_RESUME)
        self.assertTrue(answer.json()["resume"]["allowed"])

        # And this is why the service never grants a wait by default: a parked kernel
        # picks the answer up on its own 15 s poll and resumes the unit in-process
        # (`escalated_and_resolved`, the question moved to closed/). That implicit resume
        # is exactly what PRD §5 rule 5 says the service must not depend on, so
        # `escalation_wait_s` defaults to 0 and a longer park is opt-in and recorded.
        self.assertTrue(poll(lambda: "run/end" in ledger_kinds(self.settings, run_id),
                             timeout=60), "the parked kernel never finished")
        outcomes = [json.loads(line)["payload"]["outcome"] for line in
                    (self.settings.kernel_dir / "runs" / run_id / "ledger.jsonl")
                    .read_text(encoding="utf-8").splitlines()
                    if json.loads(line)["kind"] == "unit/outcome"]
        self.assertEqual(outcomes, ["escalated_and_resolved"])
        self.assertEqual([p.name for p in stub_questions(self.settings, "closed")],
                         [f"QUESTION_{run_id}_{WORK_UNIT}.md"])

        # The run is closed, so a resume is refused — and nothing was resumed implicitly
        # by the service itself.
        self.assertEqual(self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()["state"],
                         lifecycle.STATE_FINISHED)
        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 409, resume.text)
        self.assertEqual(resume.json()["error"], "run_not_resumable")


class NonEscalatingRunTests(_StubKernelCase):
    """A dry run cannot escalate, so it must never be watched at all."""

    def test_dry_run_answers_immediately_with_200(self):
        started = time.perf_counter()
        response = self.client.post(
            "/v1/runs", headers={**AUTH, "Idempotency-Key": self.idempotency_key()},
            json={"manifest": {"units": [{"work_unit": WORK_UNIT, "role": "security_auditor",
                                          "boundary": "docs", "task": "no-op",
                                          "output_file": "docs/F2_DRY.md"}]},
                  "dryRun": True})
        elapsed = time.perf_counter() - started
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["observedForSeconds"], 0.0)
        self.assertNotEqual(body["state"], lifecycle.STATE_AWAITING_ESCALATION)
        self.assertEqual(body["escalationIds"], [])
        self.assertLess(elapsed, PROMPT_LIMIT_S)


if __name__ == "__main__":
    unittest.main()
