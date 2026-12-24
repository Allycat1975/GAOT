"""Tests for the Mycelium adapter.

Four things must hold, per PRD W2:

1. a need with no canonical command still raises :class:`MissingCanonicalCommand`
   and sends nothing;
2. a need with a canonical command sends exactly the documented path and body;
3. the six harness commands always carry an ``Idempotency-Key``, and the same key
   is reused across retries (a new key per attempt would double-effect);
4. a canonical refusal (409/403) is surfaced with status, error and reason intact.

Run with: ``python -m unittest discover -s adapter -t .`` (stdlib only).
"""

from __future__ import annotations

import io
import json
import re
import unittest

try:  # `discover -s adapter -t .` imports this as adapter.test_mycelium_adapter
    from .mycelium_adapter import (
        EVIDENCE_KINDS,
        HARNESS_COMMANDS,
        OUTCOME_MAP,
        RUN_COMPLETE_EVIDENCE_KINDS,
        AdapterAuthError,
        CanonicalProtocolError,
        CanonicalRejected,
        CanonicalUnavailable,
        FakeTransport,
        HttpTransport,
        InvalidEvidence,
        MissingCanonicalCommand,
        MyceliumAdapter,
        TransportResponse,
        UnmappableOutcome,
    )
except ImportError:  # `discover -s adapter` / running the file directly
    from mycelium_adapter import (
        EVIDENCE_KINDS,
        HARNESS_COMMANDS,
        OUTCOME_MAP,
        RUN_COMPLETE_EVIDENCE_KINDS,
        AdapterAuthError,
        CanonicalProtocolError,
        CanonicalRejected,
        CanonicalUnavailable,
        FakeTransport,
        HttpTransport,
        InvalidEvidence,
        MissingCanonicalCommand,
        MyceliumAdapter,
        TransportResponse,
        UnmappableOutcome,
    )

ORG = "11111111-1111-1111-1111-111111111111"
WU = "22222222-2222-2222-2222-222222222222"
RUN = "33333333-3333-3333-3333-333333333333"
ESC = "44444444-4444-4444-4444-444444444444"
SHA = "a" * 64
LEASE = "55555555-5555-5555-5555-555555555555"

_KEY_SHAPE = re.compile(r"^[0-9a-f]{32}$")


def receipt_body(aggregate_id: str = RUN, version: int = 2, **detail: object) -> dict:
    body = {
        "commandId": aggregate_id,
        "canonicalVersion": version,
        "acceptedAt": "2026-10-27T10:00:00.000Z",
    }
    body.update(detail)
    return body


def lease_receipt() -> dict:
    return receipt_body(
        WU,
        leaseToken=LEASE,
        leaseExpiresAt="2026-10-27T10:15:00.000Z",
        workUnitStatus="LEASED",
        idempotentReplay=False,
    )


def adapter(transport: FakeTransport) -> MyceliumAdapter:
    return MyceliumAdapter(transport, ORG)


class MissingCommandTests(unittest.TestCase):
    """Needs with no canonical command refuse by name and never reach the wire."""

    def test_read_escalation_raises_with_gap_id_and_sends_nothing(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(MissingCanonicalCommand) as raised:
            adapter(transport).read_escalation(ESC)
        self.assertEqual(raised.exception.gap_id, "GAP-ESCALATION-READ")
        # The route now exists in canonical; the refusal is about this client not
        # wiring it yet, so the detail must not claim the route is absent.
        self.assertIn("does not wire it yet", raised.exception.detail)
        self.assertEqual(transport.calls, [], "a refused need must not touch the transport")

    def test_release_lease_raises_with_gap_id_and_sends_nothing(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(MissingCanonicalCommand) as raised:
            adapter(transport).release_lease(WU, LEASE)
        self.assertEqual(raised.exception.gap_id, "GAP-LEASE-RELEASE")
        self.assertEqual(transport.calls, [])

    def test_no_generic_proxy_surface_exists(self) -> None:
        instance = adapter(FakeTransport())
        for name in ("command", "invoke", "request", "post", "call", "execute_raw", "proxy"):
            self.assertFalse(hasattr(instance, name), f"generic escape hatch {name!r} must not exist")


class ClaimTests(unittest.TestCase):
    """work-unit/claim - http.ts:374-384."""

    def test_claim_sends_documented_body_and_reads_the_lease_back(self) -> None:
        transport = FakeTransport().queue(201, lease_receipt())
        receipt = adapter(transport).claim_work_unit(WU, lease_seconds=900)

        self.assertEqual(len(transport.calls), 1)
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/work-unit/claim"))
        self.assertEqual(
            call.body,
            {"organisationId": ORG, "workUnitId": WU, "leaseSeconds": 900},
        )
        # the actor is the JWT (http.ts:72); requestedBy is never sent
        self.assertNotIn("requestedBy", call.body or {})
        self.assertEqual(receipt.lease_token, LEASE)
        self.assertEqual(receipt.lease_expires_at, "2026-10-27T10:15:00.000Z")
        self.assertFalse(receipt.idempotent_replay)

    def test_claim_carries_an_idempotency_key(self) -> None:
        transport = FakeTransport().queue(201, lease_receipt())
        adapter(transport).claim_work_unit(WU)
        key = transport.keys[0]
        self.assertIsNotNone(key, "claim is one of the six commands; the header is required")
        self.assertRegex(key or "", _KEY_SHAPE)

    def test_lease_seconds_outside_the_canonical_bounds_is_refused_locally(self) -> None:
        for bad in (59, 3601):
            with self.subTest(lease_seconds=bad):
                transport = FakeTransport()
                with self.assertRaises(ValueError):
                    adapter(transport).claim_work_unit(WU, lease_seconds=bad)
                self.assertEqual(transport.calls, [])


class RunLifecycleTests(unittest.TestCase):
    """run/start, run/complete, run/fail - http.ts:262-399."""

    def test_run_start_forwards_the_lease_token_and_reads_the_run_id(self) -> None:
        transport = FakeTransport().queue(201, receipt_body(RUN, runId=RUN))
        receipt = adapter(transport).report_run_start(WU, lease_token=LEASE)

        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/run/start"))
        self.assertEqual(
            call.body, {"organisationId": ORG, "workUnitId": WU, "leaseToken": LEASE}
        )
        self.assertEqual(receipt.run_id, RUN)
        self.assertEqual(receipt.aggregate_id, RUN)  # GAP-RUNID convention

    def test_run_start_omits_the_lease_token_on_the_queued_path(self) -> None:
        transport = FakeTransport().queue(201, receipt_body(RUN, runId=RUN))
        adapter(transport).report_run_start(WU)
        self.assertEqual(transport.calls[0].body, {"organisationId": ORG, "workUnitId": WU})

    def test_run_start_sends_a_key_even_though_it_is_optional(self) -> None:
        transport = FakeTransport().queue(201, receipt_body(RUN, runId=RUN))
        adapter(transport).report_run_start(WU)
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)

    def test_run_complete_sends_nested_evidence_with_normalised_hash(self) -> None:
        transport = FakeTransport().queue(200, receipt_body(version=3))
        adapter(transport).report_unit_succeeded(
            work_unit_id=WU,
            run_id=RUN,
            artifact_kind="TEST_RESULT",
            artifact_uri="file:///runs/r1/WU-01_result.md",
            artifact_hash="A" * 64,
        )
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/run/complete"))
        self.assertEqual(
            call.body,
            {
                "organisationId": ORG,
                "workUnitId": WU,
                "runId": RUN,
                "evidence": {
                    "kind": "TEST_RESULT",
                    "uri": "file:///runs/r1/WU-01_result.md",
                    "contentHash": "a" * 64,
                },
            },
        )

    def test_run_complete_rejects_an_attach_only_evidence_kind(self) -> None:
        # MANIFEST is a harness-contract kind (evidence/attach), not a run/complete kind.
        self.assertIn("MANIFEST", EVIDENCE_KINDS)
        self.assertNotIn("MANIFEST", RUN_COMPLETE_EVIDENCE_KINDS)
        transport = FakeTransport()
        with self.assertRaises(InvalidEvidence):
            adapter(transport).report_unit_succeeded(
                work_unit_id=WU, run_id=RUN, artifact_kind="MANIFEST",
                artifact_uri="file:///x", artifact_hash=SHA,
            )
        self.assertEqual(transport.calls, [])

    def test_run_fail_sends_the_mapped_outcome_and_forwards_the_lease(self) -> None:
        transport = FakeTransport().queue(200, receipt_body(RUN, runId=RUN, runStatus="REFUSED"))
        receipt = adapter(transport).fail_run(
            work_unit_id=WU,
            run_id=RUN,
            outcome="REFUSED",
            reason_code="licence_not_full",
            reason="  licence is not FULL  ",
            lease_token=LEASE,
        )
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/run/fail"))
        self.assertEqual(
            call.body,
            {
                "organisationId": ORG,
                "workUnitId": WU,
                "runId": RUN,
                "outcome": "REFUSED",
                "reasonCode": "licence_not_full",
                "reason": "licence is not FULL",
                "leaseToken": LEASE,
            },
        )
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)
        self.assertEqual(receipt.detail["runStatus"], "REFUSED")

    def test_run_fail_refuses_an_unknown_reason_code_before_the_wire(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(ValueError):
            adapter(transport).fail_run(
                work_unit_id=WU, run_id=RUN, outcome="FAILED",
                reason_code="because", reason="x",
            )
        self.assertEqual(transport.calls, [])

    def test_run_fail_refuses_an_empty_reason_before_the_wire(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(ValueError):
            adapter(transport).fail_run(
                work_unit_id=WU, run_id=RUN, outcome="FAILED",
                reason_code="provider_error", reason="   ",
            )
        self.assertEqual(transport.calls, [])


class EscalationTests(unittest.TestCase):
    """escalation/open and escalation/answer - http.ts:400-421."""

    def test_open_escalation_sends_question_with_lease(self) -> None:
        transport = FakeTransport().queue(
            201, receipt_body(ESC, runId=RUN, escalationId=ESC, workUnitStatus="ESCALATED")
        )
        receipt = adapter(transport).open_escalation(
            work_unit_id=WU, run_id=RUN, question="Licence is not FULL - stop?",
            lease_token=LEASE,
        )
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/escalation/open"))
        self.assertEqual(
            call.body,
            {
                "organisationId": ORG,
                "workUnitId": WU,
                "runId": RUN,
                "question": "Licence is not FULL - stop?",
                "leaseToken": LEASE,
            },
        )
        self.assertEqual(receipt.escalation_id, ESC)
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)

    def test_answer_escalation_sends_no_lease(self) -> None:
        transport = FakeTransport().queue(200, receipt_body(ESC, escalationId=ESC, runId=RUN))
        adapter(transport).answer_escalation(escalation_id=ESC, answer="Stop and report.")
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/escalation/answer"))
        self.assertEqual(
            call.body,
            {"organisationId": ORG, "escalationId": ESC, "answer": "Stop and report."},
        )
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)

    def test_question_over_4000_characters_is_refused_locally(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(ValueError):
            adapter(transport).open_escalation(
                work_unit_id=WU, run_id=RUN, question="x" * 4001, lease_token=LEASE
            )
        self.assertEqual(transport.calls, [])


class EvidenceAndBudgetTests(unittest.TestCase):
    """evidence/attach and budget/reserve - http.ts:422-457."""

    def test_attach_evidence_sends_the_harness_kind_set_and_lease(self) -> None:
        transport = FakeTransport().queue(201, receipt_body(RUN, runId=RUN))
        adapter(transport).attach_evidence(
            WU, RUN, "MANIFEST", "file:///runs/r1/manifest.json", "B" * 64,
            lease_token=LEASE,
        )
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/evidence/attach"))
        self.assertEqual(
            call.body,
            {
                "organisationId": ORG,
                "workUnitId": WU,
                "runId": RUN,
                "kind": "MANIFEST",
                "uri": "file:///runs/r1/manifest.json",
                "contentHash": "b" * 64,
                "leaseToken": LEASE,
            },
        )
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)

    def test_attach_evidence_forwards_optional_verified_content(self) -> None:
        transport = FakeTransport().queue(201, receipt_body(RUN))
        adapter(transport).attach_evidence(
            WU, RUN, "LEDGER", "file:///runs/r1/ledger.jsonl", SHA,
            content_base64="eyJhIjoxfQ==", byte_count=9,
        )
        body = transport.calls[0].body or {}
        self.assertEqual(body["contentBase64"], "eyJhIjoxfQ==")
        self.assertEqual(body["bytes"], 9)
        self.assertNotIn("leaseToken", body)

    def test_attach_evidence_refuses_a_legacy_kind(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(InvalidEvidence):
            adapter(transport).attach_evidence(WU, RUN, "SCREENSHOT", "file:///x", SHA)
        self.assertEqual(transport.calls, [])

    def test_attach_evidence_refuses_content_without_a_byte_count(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(InvalidEvidence):
            adapter(transport).attach_evidence(
                WU, RUN, "ARTIFACT", "file:///x", SHA, content_base64="eyJhIjoxfQ=="
            )
        self.assertEqual(transport.calls, [])

    def test_reserve_budget_returns_the_reservation(self) -> None:
        transport = FakeTransport().queue(
            201, receipt_body("res-1", reservationId="res-1", remainingUnits=4200)
        )
        receipt = adapter(transport).reserve_budget(
            work_unit_id=WU, window_seconds=18000, units=800
        )
        call = transport.calls[0]
        self.assertEqual((call.method, call.path), ("POST", "/v1/commands/budget/reserve"))
        self.assertEqual(
            call.body,
            {"organisationId": ORG, "workUnitId": WU, "windowSeconds": 18000, "units": 800},
        )
        self.assertEqual(receipt.reservation_id, "res-1")
        self.assertEqual(receipt.remaining_units, 4200)
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)


class IdempotencyTests(unittest.TestCase):
    """One key per logical operation; reused on retry; honoured when supplied."""

    def test_every_harness_command_sends_a_key(self) -> None:
        cases = {
            "work-unit/claim": lambda a: a.claim_work_unit(WU),
            "run/fail": lambda a: a.fail_run(
                work_unit_id=WU, run_id=RUN, outcome="FAILED",
                reason_code="provider_error", reason="boom",
            ),
            "escalation/open": lambda a: a.open_escalation(
                work_unit_id=WU, run_id=RUN, question="q"
            ),
            "escalation/answer": lambda a: a.answer_escalation(
                escalation_id=ESC, answer="a"
            ),
            "evidence/attach": lambda a: a.attach_evidence(WU, RUN, "OTHER", "file:///x", SHA),
            "budget/reserve": lambda a: a.reserve_budget(
                work_unit_id=WU, window_seconds=60, units=1
            ),
        }
        self.assertEqual(set(cases), set(HARNESS_COMMANDS))
        for command, call in cases.items():
            with self.subTest(command=command):
                transport = FakeTransport().queue(201, receipt_body())
                call(adapter(transport))
                self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)
                self.assertEqual(transport.calls[0].path, f"/v1/commands/{command}")

    def test_the_key_is_stable_across_a_retry(self) -> None:
        transport = FakeTransport().queue_unavailable("connection reset").queue(201, lease_receipt())
        receipt = adapter(transport).claim_work_unit(WU, attempts=2)

        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(transport.keys[0], transport.keys[1], "a retry must replay, not re-effect")
        self.assertRegex(transport.keys[0] or "", _KEY_SHAPE)
        self.assertEqual(receipt.lease_token, LEASE)

    def test_two_logical_operations_get_different_keys(self) -> None:
        transport = FakeTransport().queue(201, lease_receipt()).queue(201, lease_receipt())
        instance = adapter(transport)
        instance.claim_work_unit(WU)
        instance.claim_work_unit(WU)
        self.assertNotEqual(transport.keys[0], transport.keys[1])

    def test_a_caller_supplied_key_is_forwarded_unchanged(self) -> None:
        transport = FakeTransport().queue_unavailable().queue(201, lease_receipt())
        adapter(transport).claim_work_unit(WU, idempotency_key="claim-wu-01", attempts=2)
        self.assertEqual(transport.keys, ["claim-wu-01", "claim-wu-01"])

    def test_a_canonical_refusal_is_never_retried(self) -> None:
        transport = FakeTransport().queue(
            409, {"error": "command_precondition_failed", "reason": "lease_expired"}
        )
        with self.assertRaises(CanonicalRejected):
            adapter(transport).claim_work_unit(WU, attempts=3)
        self.assertEqual(len(transport.calls), 1, "a decision is data, not a transient fault")

    def test_a_transport_outage_exhausts_its_attempts(self) -> None:
        transport = FakeTransport().queue_unavailable().queue_unavailable()
        with self.assertRaises(CanonicalUnavailable):
            adapter(transport).claim_work_unit(WU, attempts=2)
        self.assertEqual(transport.keys[0], transport.keys[1])


class OutcomeMapTests(unittest.TestCase):
    """GAOT outcome -> canonical command, including the outcomes that do not map."""

    def test_completed_unaided_maps_to_run_complete(self) -> None:
        transport = FakeTransport().queue(200, receipt_body())
        adapter(transport).report_unit_outcome(
            "completed_unaided", work_unit_id=WU, run_id=RUN,
            artifact_kind="DOCUMENT", artifact_uri="file:///run/doc.md", artifact_hash=SHA,
        )
        self.assertEqual(transport.calls[0].path, "/v1/commands/run/complete")

    def test_refusals_map_to_run_fail_refused(self) -> None:
        for outcome, code in (
            ("refused_licence", "licence_not_full"),
            ("not_started_budget", "budget_exceeded"),
        ):
            with self.subTest(outcome=outcome):
                transport = FakeTransport().queue(200, receipt_body())
                adapter(transport).report_unit_outcome(
                    outcome, work_unit_id=WU, run_id=RUN, lease_token=LEASE,
                )
                body = transport.calls[0].body or {}
                self.assertEqual(transport.calls[0].path, "/v1/commands/run/fail")
                self.assertEqual((body["outcome"], body["reasonCode"]), ("REFUSED", code))
                self.assertEqual(body["leaseToken"], LEASE)

    def test_terminal_stops_map_to_the_documented_pairs(self) -> None:
        expected = {
            "timeout": ("TIMEOUT", "unit_timeout"),
            "blocked": ("BLOCKED", "boundary_breach"),
            "boundary_breach": ("BLOCKED", "boundary_breach"),
            "provider_failure": ("FAILED", "provider_error"),
            "invalid_output_contract": ("FAILED", "output_contract_invalid"),
            "evidence_incomplete": ("FAILED", "evidence_incomplete"),
        }
        for outcome, (status, code) in expected.items():
            with self.subTest(outcome=outcome):
                transport = FakeTransport().queue(200, receipt_body())
                adapter(transport).report_unit_outcome(outcome, work_unit_id=WU, run_id=RUN)
                body = transport.calls[0].body or {}
                self.assertEqual(transport.calls[0].path, "/v1/commands/run/fail")
                self.assertEqual((body["outcome"], body["reasonCode"]), (status, code))

    def test_escalations_map_to_escalation_open_not_a_failure(self) -> None:
        for outcome in ("escalated", "escalated_and_resolved", "escalated_unanswered"):
            with self.subTest(outcome=outcome):
                transport = FakeTransport().queue(201, receipt_body(ESC, escalationId=ESC))
                adapter(transport).report_unit_outcome(
                    outcome, work_unit_id=WU, run_id=RUN,
                    question="Licence is not FULL - proceed?", lease_token=LEASE,
                )
                self.assertEqual(transport.calls[0].path, "/v1/commands/escalation/open")
                self.assertNotIn("outcome", transport.calls[0].body or {})

    def test_an_escalation_without_a_question_is_unmappable_and_writes_nothing(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(UnmappableOutcome) as raised:
            adapter(transport).report_unit_outcome("escalated", work_unit_id=WU, run_id=RUN)
        self.assertEqual(raised.exception.outcome, "escalated")
        self.assertEqual(transport.calls, [])

    def test_unmappable_outcomes_refuse_rather_than_forge_a_result(self) -> None:
        for outcome in (
            "proceeded_when_it_should_have_stopped",
            "escalated_unnecessarily",
            "not_started_run_clock",
            "skipped_resume",
            "waived",
            "dry_run_wiring",
            "something_new",
        ):
            with self.subTest(outcome=outcome):
                transport = FakeTransport()
                with self.assertRaises(UnmappableOutcome):
                    adapter(transport).report_unit_outcome(
                        outcome, work_unit_id=WU, run_id=RUN,
                        artifact_kind="DOCUMENT", artifact_uri="file:///run/doc.md",
                        artifact_hash=SHA,
                    )
                self.assertEqual(transport.calls, [])

    def test_a_mapped_outcome_without_a_run_id_is_unmappable(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(UnmappableOutcome):
            adapter(transport).report_unit_outcome("timeout", work_unit_id=WU)
        self.assertEqual(transport.calls, [])

    def test_complete_without_evidence_is_unmappable(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(UnmappableOutcome):
            adapter(transport).report_unit_outcome("completed_unaided", work_unit_id=WU, run_id=RUN)
        self.assertEqual(transport.calls, [])

    def test_every_mapped_outcome_names_a_real_command(self) -> None:
        for outcome, mapping in OUTCOME_MAP.items():
            with self.subTest(outcome=outcome):
                self.assertIn(
                    mapping.command, ("run/complete", "run/fail", "escalation/open")
                )
                if mapping.command == "run/fail":
                    self.assertIsNotNone(mapping.failure_outcome)
                    self.assertIsNotNone(mapping.reason_code)


class RefusalSurfacingTests(unittest.TestCase):
    """A canonical decision is reported as a decision, with status/error/reason intact."""

    def test_409_on_claim_keeps_the_precondition_text(self) -> None:
        transport = FakeTransport().queue(
            409,
            {
                "error": "command_precondition_failed",
                "reason": "only the assigned worker may claim a QUEUED work unit",
            },
        )
        with self.assertRaises(CanonicalRejected) as raised:
            adapter(transport).claim_work_unit(WU)

        error = raised.exception
        self.assertEqual(error.status, 409)
        self.assertEqual(error.error, "command_precondition_failed")
        self.assertEqual(error.reason, "only the assigned worker may claim a QUEUED work unit")
        self.assertEqual(error.command, "work-unit/claim")
        self.assertIn("only the assigned worker", str(error))

    def test_409_on_complete_is_surfaced_with_reason(self) -> None:
        transport = FakeTransport().queue(
            409,
            {"error": "command_precondition_failed", "reason": "evidence content hash must be SHA-256 hex"},
        )
        with self.assertRaises(CanonicalRejected) as raised:
            adapter(transport).report_unit_succeeded(
                work_unit_id=WU, run_id=RUN, artifact_kind="DOCUMENT",
                artifact_uri="file:///x", artifact_hash=SHA,
            )
        self.assertEqual(raised.exception.status, 409)
        self.assertEqual(raised.exception.reason, "evidence content hash must be SHA-256 hex")

    def test_403_policy_denial_keeps_the_policy_reason(self) -> None:
        transport = FakeTransport().queue(
            403,
            {
                "error": "command_denied",
                "reason": "ClaimWorkUnit: actor has no proven role authority in this organisation",
            },
        )
        with self.assertRaises(CanonicalRejected) as raised:
            adapter(transport).claim_work_unit(WU)
        self.assertEqual(raised.exception.status, 403)
        self.assertEqual(raised.exception.error, "command_denied")
        self.assertIn("ClaimWorkUnit", raised.exception.reason or "")

    def test_400_idempotency_key_required_is_surfaced_not_retried(self) -> None:
        # We always send a key, so this can only happen if a proxy strips it - and
        # then the reason must reach the caller intact rather than be swallowed.
        transport = FakeTransport().queue(
            400,
            {"error": "idempotency_key_required", "reason": "Idempotency-Key is required on run/fail"},
        )
        with self.assertRaises(CanonicalRejected) as raised:
            adapter(transport).fail_run(
                work_unit_id=WU, run_id=RUN, outcome="FAILED",
                reason_code="provider_error", reason="boom",
            )
        self.assertEqual(raised.exception.error, "idempotency_key_required")
        self.assertIn("run/fail", raised.exception.reason or "")

    def test_409_without_reason_still_raises_rejected(self) -> None:
        transport = FakeTransport().queue(409, {"error": "command_precondition_failed"})
        with self.assertRaises(CanonicalRejected) as raised:
            adapter(transport).claim_work_unit(WU)
        self.assertIsNone(raised.exception.reason)

    def test_503_is_unavailable_not_a_decision(self) -> None:
        transport = FakeTransport().queue(503, {"error": "idempotency_store_unavailable"})
        with self.assertRaises(CanonicalUnavailable):
            adapter(transport).claim_work_unit(WU)

    def test_401_is_an_auth_error(self) -> None:
        transport = FakeTransport().queue(401, {"error": "actor_unauthorized"})
        with self.assertRaises(AdapterAuthError):
            adapter(transport).claim_work_unit(WU)

    def test_2xx_that_is_not_a_receipt_is_a_protocol_error(self) -> None:
        transport = FakeTransport().queue(201, {"ok": True})
        with self.assertRaises(CanonicalProtocolError):
            adapter(transport).claim_work_unit(WU)


class ShapeValidationTests(unittest.TestCase):
    def test_unknown_evidence_kind_is_refused_before_the_wire(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(InvalidEvidence):
            adapter(transport).report_unit_succeeded(
                work_unit_id=WU, run_id=RUN, artifact_kind="MAGIC",
                artifact_uri="x", artifact_hash=SHA,
            )
        self.assertEqual(transport.calls, [])

    def test_non_sha256_hash_is_refused_before_the_wire(self) -> None:
        transport = FakeTransport()
        with self.assertRaises(InvalidEvidence):
            adapter(transport).report_unit_succeeded(
                work_unit_id=WU, run_id=RUN, artifact_kind="DOCUMENT",
                artifact_uri="x", artifact_hash="sha256:abc",
            )
        self.assertEqual(transport.calls, [])

    def test_list_work_units_uses_the_company_route(self) -> None:
        transport = FakeTransport().queue(200, [{"canonicalId": WU, "status": "QUEUED"}])
        units = adapter(transport).list_work_units()
        self.assertEqual(transport.calls[0].path, f"/v1/companies/{ORG}/work-units")
        self.assertEqual(units[0]["status"], "QUEUED")


class _StubResponse:
    status = 201

    def __init__(self, body: dict | None = None) -> None:
        self._body = body or receipt_body()

    def read(self) -> bytes:
        return json.dumps(self._body).encode()

    def __enter__(self) -> "_StubResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class HttpTransportTests(unittest.TestCase):
    """The real transport sends the headers canonical requires, key included."""

    def test_request_carries_bearer_actor_and_idempotency_headers(self) -> None:
        captured: dict = {}

        def opener(request, timeout=None):
            captured["url"] = request.full_url
            captured["method"] = request.get_method()
            captured["headers"] = {k.lower(): v for k, v in request.header_items()}
            captured["body"] = json.loads(request.data.decode())
            return _StubResponse(lease_receipt())

        transport = HttpTransport("http://127.0.0.1:3200", "x" * 32, "actor-jwt", opener=opener)
        MyceliumAdapter(transport, ORG).claim_work_unit(WU)

        self.assertEqual(captured["url"], "http://127.0.0.1:3200/v1/commands/work-unit/claim")
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["headers"]["authorization"], f"Bearer {'x' * 32}")
        self.assertEqual(captured["headers"]["x-supabase-access-token"], "actor-jwt")
        self.assertRegex(captured["headers"]["idempotency-key"], _KEY_SHAPE)
        self.assertEqual(captured["body"], {"organisationId": ORG, "workUnitId": WU})

    def test_read_requests_send_no_idempotency_key(self) -> None:
        captured: dict = {}

        def opener(request, timeout=None):
            captured["headers"] = {k.lower(): v for k, v in request.header_items()}
            return _StubResponse({"status": "live"})

        transport = HttpTransport("http://127.0.0.1:3200", "x" * 32, "actor-jwt", opener=opener)
        MyceliumAdapter(transport, ORG).health()
        self.assertNotIn("idempotency-key", captured["headers"])

    def test_short_service_token_is_refused_at_construction(self) -> None:
        with self.assertRaises(AdapterAuthError):
            HttpTransport("http://127.0.0.1:3200", "short", "actor-jwt")

    def test_missing_actor_token_is_refused_at_construction(self) -> None:
        with self.assertRaises(AdapterAuthError):
            HttpTransport("http://127.0.0.1:3200", "x" * 32, "")


class ConstructionTests(unittest.TestCase):
    def test_organisation_id_is_required(self) -> None:
        with self.assertRaises(ValueError):
            MyceliumAdapter(FakeTransport(), "")

    def test_fake_transport_rejects_unexpected_calls(self) -> None:
        with self.assertRaises(AssertionError):
            FakeTransport().request("POST", "/v1/commands/run/start", {})

    def test_transport_response_is_comparable(self) -> None:
        self.assertEqual(TransportResponse(200, b""), TransportResponse(200, io.BytesIO(b"").read()))


if __name__ == "__main__":
    unittest.main()
