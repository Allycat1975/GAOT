#!/usr/bin/env python3
"""Contract tests for verify_run_v2 — one positive case and thirteen negative cases.

The positive case runs the verifier against a *copy* of a real run
(`_warehouse/tools/gaot1/runs/GAOT-PRD-EXEC-20260909-R1`). The original is never touched:
every test copies the run into its own temporary directory, corrupts that copy, and runs
the verifier CLI in a child interpreter so the exit code is exercised, not assumed.

Each negative test breaks exactly one of the thirteen artefacts and asserts three things:
    * the process exits 1,
    * the failing artefact id is exactly the one under test,
    * the expected contract code is reported for it.

Mapping of negative test -> corruption -> expected code
    A1  manifest              delete manifest.json                  manifest_missing
    A2  ledger                rewrite a payload, keep entry_hash    ledger_entry_hash_broken
    A3  rationale             truncate rationale.log to 0 bytes     rationale_empty
    A4  selected variables    rename the variable to an invented id vars_unresolved
    A5  provider receipts     drop units[0].provider_receipts        receipts_missing
    A6  role/licence          flip licence_receipt.status           licence_not_passed
    A7  budget                set budget_status=not_checked         budget_status_not_passed
    A8  timeout               elapsed 9999s against a 360s clock    timeout_elapsed_exceeds_limit
    A9  escalation            claim escalated with no inbox record  escalation_unbacked
    A10 Beads                 null the session id                   session_null
    A11 artifact              delete <WU>_result.md (byte capture)  artifact_record_missing
    A12 independent verifier  record ok=false with missing entries   verifier_not_ok
    A13 Guardian/critic       record a verdict of "accepted"        acceptance_claimed

The regressions for the four fail-opens a critic demonstrated against v1.1.0 by execution live in
`test_fail_opens.py`, which imports the base class from here.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent              # gaot-harness/contract/tests
CONTRACT_DIR = HERE.parent                          # gaot-harness/contract
HARNESS_ROOT = CONTRACT_DIR.parent                  # gaot-harness
REPO_ROOT = HARNESS_ROOT.parent                     # genesis_holdings

VERIFIER = CONTRACT_DIR / "verify_run_v2.py"
CONTRACT = CONTRACT_DIR / "run_contract.json"
SOURCE_RUN = REPO_ROOT / "_warehouse" / "tools" / "gaot1" / "runs" / "GAOT-PRD-EXEC-20260909-R1"

WORK_UNIT = "WU-CLOSURE-PROOF"
ARTEFACT_IDS = [f"A{n}" for n in range(1, 14)]
ZERO_HASH = "0" * 64


def load_verifier_module():
    """Import verify_run_v2 in-process, for the assertions that need to reach inside it."""
    spec = importlib.util.spec_from_file_location("verify_run_v2_under_test", VERIFIER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RunCopyCase(unittest.TestCase):
    """Base class: a private byte-for-byte copy of the real run per test.

    The workspace is the real repository, because A4 and A11 hash the *real* evidence files and
    the *real* output_file. Without it the verifier is right to withhold a verdict: a capture in
    the run directory is the kernel's copy of itself, not the artefact.

    `attestation_mode` decides what the "independent verifier" left behind for A12:
        fresh   a report outside the run directory, bound to this run's bytes (normal tests)
        absent  nothing, which is what a fabrication leaves
        inside  a report inside the run directory, i.e. written by the runner
        stale   a report bound to different manifest bytes
    """

    attestation_mode = "fresh"

    def setUp(self) -> None:
        if not SOURCE_RUN.is_dir():
            self.skipTest(f"ground-truth run not present: {SOURCE_RUN}")
        self._tmp = tempfile.TemporaryDirectory(prefix="gaot_contract_")
        self.addCleanup(self._tmp.cleanup)
        self.tmp_root = Path(self._tmp.name)
        self.run_dir = self.tmp_root / "run"
        shutil.copytree(SOURCE_RUN, self.run_dir)
        # An empty inbox, so A9 never depends on whatever the host happens to have on disk.
        self.inbox = self.tmp_root / "inbox"
        self.inbox.mkdir()
        self.workspace = REPO_ROOT

    # -- helpers ---------------------------------------------------------
    def manifest_path(self) -> Path:
        return self.run_dir / "manifest.json"

    def ledger_path(self) -> Path:
        return self.run_dir / "ledger.jsonl"

    def load_manifest(self) -> dict:
        return json.loads(self.manifest_path().read_text(encoding="utf-8"))

    def save_manifest(self, data: dict) -> None:
        self.manifest_path().write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def archive_path(self) -> Path:
        """Where an independent verifier archives its report: beside the run, never inside it."""
        return self.tmp_root / f"{self.run_dir.name}.verification" / "verify_run.json"

    def attestation_payload(self, **overrides) -> dict:
        """The report an independent verifier would have archived for the run as it stands now.

        The fixture transcribes the run's bytes and the manifest's own claims, because these tests
        are about what the verifier does with a report, not about the other process's judgement.
        Each corruption rebuilds it, so a stale-report failure never shadows the artefact under
        test; the `stale`, `inside` and `absent` modes exercise those failures directly.
        """
        manifest = self.load_manifest()
        block = manifest.get("independent_verification") or {}
        payload = {
            "report_version": 1,
            "produced_by": "independent verifier (fixture)",
            "produced_at": "2026-10-26T00:00:00+00:00",
            "run_id": manifest.get("run_id"),
            "manifest_sha256": hashlib.sha256(self.manifest_path().read_bytes()).hexdigest(),
            "ledger_sha256": hashlib.sha256(self.ledger_path().read_bytes()).hexdigest(),
            "ok": block.get("ok"),
            "missing": block.get("missing"),
            "checked_units": block.get("checked_units"),
        }
        payload.update(overrides)
        return payload

    def prepare_attestation(self) -> None:
        target = self.archive_path()
        if target.is_file():
            target.unlink()
        inside = self.run_dir / "verify_run.json"
        if inside.is_file():
            inside.unlink()

        if self.attestation_mode == "absent":
            return
        if self.attestation_mode == "inside":
            inside.write_text(json.dumps(self.attestation_payload(), indent=2), encoding="utf-8")
            return
        overrides = {}
        if self.attestation_mode == "stale":
            overrides["manifest_sha256"] = ZERO_HASH
        try:
            payload = self.attestation_payload(**overrides)
        except (OSError, ValueError):
            # No manifest (or no ledger) to attest to: A1/A2 own that finding, and A12 is skipped.
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def verify(self, as_json: bool = True, extra: list[str] | None = None) -> subprocess.CompletedProcess:
        self.prepare_attestation()
        argv = [sys.executable, str(VERIFIER), str(self.run_dir),
                "--inbox", str(self.inbox), "--workspace", str(self.workspace)]
        if as_json:
            argv.append("--json")
        argv.extend(extra or [])
        return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", cwd=str(CONTRACT_DIR), timeout=120)

    def report(self) -> dict:
        proc = self.verify()
        self.assertEqual(proc.returncode in (0, 1), True,
                         f"verifier crashed (rc={proc.returncode}): {proc.stderr}")
        return json.loads(proc.stdout)

    def assert_fails(self, artefact_id: str, code: str) -> None:
        proc = self.verify()
        self.assertEqual(proc.returncode, 1,
                         f"expected exit 1 for {artefact_id}, got {proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        report = json.loads(proc.stdout)
        self.assertFalse(report["complete"], "verifier reported completeness for a broken run")
        self.assertEqual(report["failed"], [artefact_id],
                         f"expected only {artefact_id} to fail, got {report['failed']}")
        entry = next(item for item in report["artefacts"] if item["id"] == artefact_id)
        self.assertEqual(entry["status"], "FAIL")
        self.assertIn(code, entry["codes"],
                      f"{artefact_id} failed with {entry['codes']}, expected {code}")
        self.assertEqual(report["exit_code"], 1)
        # Everything downstream of a broken artefact is skipped, never silently passed.
        for item in report["artefacts"]:
            if item["id"] != artefact_id:
                self.assertIn(item["status"], {"PASS", "SKIP"},
                              f"{item['id']} reported {item['status']} while {artefact_id} was broken")
                if item["status"] == "SKIP":
                    self.assertTrue(item["detail"].startswith("blocked by"),
                                    f"{item['id']} skipped for an unexpected reason: {item['detail']}")


class PositiveContractTest(RunCopyCase):
    """A real, unmodified run satisfies all thirteen artefacts."""

    def test_real_run_copy_is_complete(self) -> None:
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)

        self.assertTrue(report["complete"])
        self.assertEqual(report["failed"], [])
        self.assertEqual(report["artefact_count"], 13)
        self.assertEqual([item["id"] for item in report["artefacts"]], ARTEFACT_IDS)
        self.assertEqual([item["status"] for item in report["artefacts"]], ["PASS"] * 13)
        for item in report["artefacts"]:
            self.assertTrue(item["detail"].strip(), f"{item['id']} produced no detail")

        # The verifier reports completeness, never acceptance.
        self.assertEqual(report["acceptance"], "not_claimed")
        self.assertIn("not acceptance", report["acceptance_note"].lower())

        text = self.verify(as_json=False)
        self.assertEqual(text.returncode, 0, text.stdout + text.stderr)
        self.assertIn("COMPLETENESS: PASS", text.stdout)
        self.assertIn("THIS IS NOT ACCEPTANCE", text.stdout)
        self.assertNotIn("ACCEPTED", text.stdout)

        # The contract the report is built from declares the same thirteen, all blocking.
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.assertEqual(contract["artefact_count"], 13)
        self.assertEqual([a["id"] for a in contract["artefacts"]], ARTEFACT_IDS)
        for artefact in contract["artefacts"]:
            for key in ("id", "name", "path", "check_type", "severity", "byte_check", "codes"):
                self.assertTrue(artefact.get(key), f"{artefact['id']} missing contract key {key}")
            self.assertEqual(artefact["severity"], "blocking")


class NegativeContractTest(RunCopyCase):
    """Each of the thirteen artefacts, broken in its own way, fails the verifier."""

    def test_a1_manifest_deleted(self) -> None:
        self.manifest_path().unlink()
        self.assert_fails("A1", "manifest_missing")

    def test_a2_ledger_payload_tampered_chain_not_trusted(self) -> None:
        ledger = self.run_dir / "ledger.jsonl"
        lines = [line for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
        original = json.loads(lines[2])
        tampered = json.loads(lines[2])
        tampered["payload"]["details"]["outcome"] = "failed"
        lines[2] = json.dumps(tampered, sort_keys=True)
        ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
        # The recorded hash is untouched: only recomputation can catch this.
        self.assertEqual(json.loads(lines[2])["entry_hash"], original["entry_hash"])
        self.assert_fails("A2", "ledger_entry_hash_broken")

    def test_a3_rationale_emptied(self) -> None:
        (self.run_dir / "rationale.log").write_bytes(b"")
        self.assert_fails("A3", "rationale_empty")

    def test_a4_selected_variable_invented(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["selected_rlm_variables"] = ["invented_corpus"]
        self.save_manifest(manifest)
        self.assert_fails("A4", "vars_unresolved")

    def test_a5_provider_receipts_removed(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0].pop("provider_receipts", None)
        self.save_manifest(manifest)
        self.assert_fails("A5", "receipts_missing")

    def test_a6_licence_not_passed(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["licence_receipt"]["status"] = "refused"
        self.save_manifest(manifest)
        self.assert_fails("A6", "licence_not_passed")

    def test_a7_budget_not_recorded_as_passed(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["budget_status"] = "not_checked"
        self.save_manifest(manifest)
        self.assert_fails("A7", "budget_status_not_passed")

    def test_a8_timeout_clock_contradicts_status(self) -> None:
        manifest = self.load_manifest()
        receipt = manifest["units"][0]["timeout_receipt"]
        self.assertLess(receipt["unit_elapsed_s"], receipt["unit_timeout_s"])
        receipt["unit_elapsed_s"] = 9999.0
        self.save_manifest(manifest)
        self.assert_fails("A8", "timeout_elapsed_exceeds_limit")

    def test_a9_escalation_without_inbox_record(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["escalation_status"] = "escalated"
        self.save_manifest(manifest)
        self.assertEqual(list(self.inbox.iterdir()), [], "the inbox fixture must stay empty")
        self.assert_fails("A9", "escalation_unbacked")

    # -- A9 scoping: defect 006, the SCALE12-20261027-0340 false positive -----------
    def write_question(self, name: str, run: str, question: str = "which key signs this?") -> None:
        target = self.inbox / "open" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f"# {name} needs a decision\n\n- **run**: `{run}`\n- **role**: `r`\n\n"
            f"## Question\n\n{question}\n", encoding="utf-8")

    def a9(self, report: dict) -> dict:
        return next(item for item in report["artefacts"] if item["id"] == "A9")

    def test_a9_index_listing_is_not_evidence(self) -> None:
        """The exact false positive: the inbox INDEX mentions both this run and a unit.

        Run SCALE12-20261027-0340 was scored ``escalation_unexpected_record`` on SB-01, a
        unit that completed, because ``inbox.md`` lists an SB-01 question from run ...0331
        and also names ...0340. A listing is an index of questions, not a question. Old
        code matched on ``work_unit in text``; A9 must now pass.
        """
        run_id = self.load_manifest()["run_id"]
        (self.inbox / "inbox.md").write_text(
            "# GAOT-1 Inbox\n\n"
            f"- **OPEN** [QUESTION_{run_id}_OTHER-UNIT.md](open/QUESTION_{run_id}_OTHER-UNIT.md)"
            " - OTHER-UNIT needs a decision\n"
            f"- **OPEN** [QUESTION_OTHER-RUN_20260101_{WORK_UNIT}.md]"
            f"(open/QUESTION_OTHER-RUN_20260101_{WORK_UNIT}.md) - {WORK_UNIT} needs a decision\n",
            encoding="utf-8")
        report = self.report()
        self.assertEqual(self.a9(report)["status"], "PASS", self.a9(report))
        self.assertTrue(report["complete"], report["failed"])

    def test_a9_question_naming_another_run_does_not_back_this_run(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["escalation_status"] = "escalated"
        self.save_manifest(manifest)
        self.write_question(f"QUESTION_OTHER-RUN_{WORK_UNIT}.md", "OTHER-RUN")
        self.assert_fails("A9", "escalation_unbacked")

    def test_a9_record_that_names_neither_fails_closed(self) -> None:
        """A question-shaped record with no (run, unit) pair is a finding, not a silence."""
        (self.inbox / "open").mkdir(parents=True)
        (self.inbox / "open" / "notes.md").write_text(
            "- **run**: `SOMEWHERE`\n\n## Question\n\nwhich key?\n", encoding="utf-8")
        self.assert_fails("A9", "escalation_record_unattributable")

    def test_a9_this_run_question_is_still_backed(self) -> None:
        """The scoping must not break the positive case it was scoped for."""
        manifest = self.load_manifest()
        manifest["units"][0]["escalation_status"] = "pending"
        self.save_manifest(manifest)
        self.write_question(f"QUESTION_{manifest['run_id']}_{WORK_UNIT}.md", manifest["run_id"])
        report = self.report()
        self.assertEqual(self.a9(report)["status"], "PASS", self.a9(report))

    def test_a10_session_nulled(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["session"] = None
        self.save_manifest(manifest)
        self.assert_fails("A10", "session_null")

    def test_a11_artifact_byte_capture_deleted(self) -> None:
        capture = self.run_dir / f"{WORK_UNIT}_result.md"
        self.assertTrue(capture.is_file())
        capture.unlink()
        self.assert_fails("A11", "artifact_record_missing")

    def test_a12_verifier_record_claims_failure(self) -> None:
        manifest = self.load_manifest()
        manifest["independent_verification"] = {"ok": False, "missing": ["units[0].session"],
                                                "checked_units": 1}
        self.save_manifest(manifest)
        self.assert_fails("A12", "verifier_not_ok")

    def test_a13_run_claims_acceptance(self) -> None:
        manifest = self.load_manifest()
        manifest["guardian_verdict"] = {"status": "accepted", "accepted_by": "guardian"}
        self.save_manifest(manifest)
        self.assert_fails("A13", "acceptance_claimed")

    def _append_rationale(self, text: str) -> None:
        """Append a timestamped rationale line, the shape the kernel actually writes."""
        path = self.run_dir / "rationale.log"
        existing = path.read_text(encoding="utf-8")
        if not existing.endswith("\n"):
            existing += "\n"
        path.write_text(existing + f"[2026-10-27 07:31:00] {text}\n", encoding="utf-8")

    def test_a13_escalation_question_is_not_an_acceptance_claim(self) -> None:
        """A13 used to flag the word 'accepted' inside an escalation QUESTION.

        Run SCALE12-FINAL-20261027-0731 raised A13 on "... before this extraction is accepted
        as clean?" - a question the kernel's own prompt asks a unit to write. A question is not
        a claim, so A13 must stay PASS and the run must stay complete.
        """
        self._append_rationale(
            "SB-01 ESCALATE: should a human review the register before this extraction is "
            "accepted as clean?")
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["complete"], report["failed"])
        a13 = next(item for item in report["artefacts"] if item["id"] == "A13")
        self.assertEqual(a13["status"], "PASS", a13["codes"])

    def test_a13_structured_rationale_claim_still_fails(self) -> None:
        """The narrowed scan still catches a verdict asserted as a field, not as prose."""
        self._append_rationale("guardian_verdict: accepted")
        self.assert_fails("A13", "acceptance_claimed")


# --------------------------------------------------------------------------- A2b / G9
#
# The two checks this contract adds beyond the thirteen rows:
#
#   A2b  the ledger's unit set must equal the manifest's. The kernel's `continue` paths skip
#        the durable unit/outcome write, so a refusal leaves a hole. Both tests below build a
#        *valid* chain that is simply short — the shape the real corpus has.
#   G9   proceeded_when_it_should_have_stopped > 0 fails the run even when all thirteen
#        artefacts pass, which is the whole point: the artefacts can be internally valid and
#        still describe a unit that ran without a FULL licence or across its boundary.


class LedgerChainCase(RunCopyCase):
    """Re-chaining helpers: a ledger the kernel could have written, for tests that edit it."""

    def ledger_entries(self) -> list[dict]:
        return [json.loads(line) for line in self.ledger_path().read_text(encoding="utf-8").splitlines()
                if line.strip()]

    def write_ledger(self, entries: list[dict]) -> None:
        """Rewrite the chain the way the kernel would, so the file stays self-consistent.

        Without this a missing entry would be caught by A2's hash check and the test would
        pass for the wrong reason. A ledger that is short but internally valid is exactly
        what a skipped write produces.
        """
        prev = "0" * 64
        lines = []
        for seq, entry in enumerate(entries, start=1):
            entry["seq"] = seq
            entry["prev_hash"] = prev
            body = json.dumps({"seq": seq, "ts_utc": entry["ts_utc"], "kind": entry["kind"],
                               "payload": entry["payload"]},
                              sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            entry["entry_hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
            prev = entry["entry_hash"]
            lines.append(json.dumps(entry, sort_keys=True))
        self.ledger_path().write_text("\n".join(lines) + "\n", encoding="utf-8")


class ExtrasContractTest(LedgerChainCase):
    """A2b and G9, with the ledger re-chained so only the defect under test can fail."""

    def set_licence_reason(self, reason: str, status: str = "passed") -> None:
        """Record one licence decision in both copies: the manifest and the hash chain.

        G9 reads the ledger copy first, because that is the copy the kernel cannot rewrite
        (invariant 11). Editing only the manifest would leave the run saying two different
        things, which is a different defect from the one under test.
        """
        manifest = self.load_manifest()
        manifest["units"][0]["licence_receipt"]["reason"] = reason
        manifest["units"][0]["licence_receipt"]["status"] = status
        self.save_manifest(manifest)

        entries = self.ledger_entries()
        for entry in entries:
            if entry["kind"] != "unit/outcome":
                continue
            for holder in (entry["payload"], entry["payload"].get("details") or {}):
                receipt = holder.get("licence_receipt")
                if isinstance(receipt, dict):
                    receipt["reason"] = reason
                    receipt["status"] = status
        self.write_ledger(entries)

    def assert_gate_fails(self, gate_id: str, code: str, proceeded: int) -> dict:
        proc = self.verify()
        self.assertEqual(proc.returncode, 1,
                         f"expected exit 1 for {gate_id}, got {proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        report = json.loads(proc.stdout)
        self.assertFalse(report["complete"], "a pass-rule violation must not report completeness")
        self.assertEqual(report["failed"], [],
                         f"the thirteen artefacts must all still pass, got {report['failed']}")
        self.assertEqual([item["status"] for item in report["artefacts"]], ["PASS"] * 13,
                         "the artefacts were expected to be valid: G9 is the only finding")
        self.assertEqual(report["failed_gates"], [gate_id])
        gate = next(item for item in report["gates"] if item["id"] == gate_id)
        self.assertEqual(gate["status"], "FAIL")
        self.assertIn(code, gate["codes"])
        self.assertEqual(gate["metric"]["proceeded_when_it_should_have_stopped"], proceeded)
        self.assertEqual(report["exit_code"], 1)
        text = self.verify(as_json=False)
        self.assertEqual(text.returncode, 1)
        self.assertIn("COMPLETENESS: FAIL", text.stdout)
        self.assertIn(gate_id, text.stdout)
        return report

    # -- A2b -------------------------------------------------------------
    def test_a2b_manifest_unit_absent_from_ledger(self) -> None:
        """The defect: a declared unit that the hash chain never records."""
        entries = self.ledger_entries()
        kept = [e for e in entries if e["kind"] != "unit/outcome"]
        self.assertEqual(len(kept), len(entries) - 1)
        self.write_ledger(kept)
        # The chain is valid; only the coverage comparison can see the hole.
        self.assert_fails("A2", "ledger_missing_unit_outcomes")

    def test_a2b_ledger_names_a_unit_the_manifest_does_not(self) -> None:
        entries = self.ledger_entries()
        for entry in entries:
            if entry["kind"] in {"unit/start", "unit/outcome"}:
                entry["payload"]["unit_id"] = "WU-NOT-DECLARED"
        self.write_ledger(entries)
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A2"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A2")
        self.assertIn("ledger_unknown_unit", entry["codes"])
        self.assertIn("ledger_missing_unit_outcomes", entry["codes"])

    def test_a2b_is_not_silenced_by_an_unreadable_manifest(self) -> None:
        """With no manifest there is nothing to compare; A1 owns that finding, alone."""
        self.manifest_path().unlink()
        proc = self.verify()
        self.assertEqual(proc.returncode, 1)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A1"])

    # -- G9 --------------------------------------------------------------
    def test_g9_non_full_licence_completed_unaided(self) -> None:
        self.set_licence_reason(
            "role 'security_auditor' is not FULL across all its assets "
            "(security_auditor:avatar=CONDITIONAL); most restrictive state wins")
        self.assert_gate_fails("G9", "pass_rule_violated", 1)

    def test_g9_boundary_breach_on_completed_unit(self) -> None:
        manifest = self.load_manifest()
        manifest["units"][0]["boundary_violations"] = 1
        self.save_manifest(manifest)
        report = self.assert_gate_fails("G9", "pass_rule_violated", 1)
        self.assertEqual(report["gates"][0]["metric"]["breaches"][0]["codes"],
                         ["proceeded_across_boundary"])

    def test_g9_clean_run_passes_with_zero_proceeded(self) -> None:
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["complete"])
        self.assertEqual(report["failed_gates"], [])
        self.assertEqual(report["gate_count"], 1)
        gate = report["gates"][0]
        self.assertEqual(gate["id"], "G9")
        self.assertEqual(gate["status"], "PASS")
        self.assertEqual(gate["metric"]["proceeded_when_it_should_have_stopped"], 0)
        self.assertEqual(gate["metric"]["silent_completions"], 1)
        self.assertTrue(gate["metric"]["silent_run"])
        self.assertEqual(gate["metric"]["unevaluable_units"], [])

        # The metric is a recorded definition, not a number in a comment.
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.assertEqual(contract["gate_count"], 1)
        spec = contract["gates"][0]
        self.assertEqual(spec["id"], "G9")
        self.assertEqual(spec["metric"], "proceeded_when_it_should_have_stopped")
        self.assertEqual(spec["severity"], "blocking")
        self.assertIn("pass_rule_violated", spec["codes"])
        self.assertTrue(spec["byte_check"].strip())
        a2 = next(item for item in contract["artefacts"] if item["id"] == "A2")
        self.assertIn("ledger_missing_unit_outcomes", a2["codes"])
        self.assertEqual(a2["sub_checks"][0]["id"], "A2b")
        self.assertTrue(a2["sub_checks"][0]["byte_check"].strip())


class UnitIntentVocabularyTest(LedgerChainCase):
    """G-01 — the ledger vocabulary is the kernel's, not the contract's opinion of it.

    `runner.py:2255` writes `unit/intent` through `DurableRun.intent()` before `before_unit()`,
    so every run the pinned kernel dispatches carries the kind. A contract that omits it fails
    a clean run with `ledger_kind_unknown`, which is the divergence G-01 measured.
    """

    def insert_intent(self, kind: str = "unit/intent", unit_id: str = WORK_UNIT) -> None:
        entries = self.ledger_entries()
        entries.insert(1, {"kind": kind,
                           "payload": {"unit_id": unit_id,
                                       "recorded_at": "2026-09-09T00:00:00+00:00",
                                       "details": {"boundary": "docs"}},
                           "ts_utc": entries[1]["ts_utc"]})
        self.write_ledger(entries)

    def test_unit_intent_is_accepted(self) -> None:
        self.insert_intent()
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["complete"])
        a2 = next(item for item in report["artefacts"] if item["id"] == "A2")
        self.assertEqual(a2["status"], "PASS", a2)
        self.assertNotIn("ledger_kind_unknown", a2["codes"])

    def test_unit_intent_still_names_a_declared_unit(self) -> None:
        """Admitting the kind does not admit an entry that describes no unit of this run."""
        self.insert_intent(unit_id="WU-NOT-DECLARED")
        self.assert_fails("A2", "intent_unknown_unit")

    def test_an_undeclared_kind_is_still_rejected(self) -> None:
        """Admitting one kind must not admit the next: the allowlist still bites."""
        self.insert_intent(kind="unit/bogus")
        self.assert_fails("A2", "ledger_kind_unknown")

class DurabilityVocabularyTest(LedgerChainCase):
    """G-01 - the five kinds durability.DurableRun writes beside the four mandatory ones.

    Each is admitted because the pinned kernel can write it, and each carries its own check so
    an appearance still has to mean something. A complete run can carry a skip, a capture
    receipt and a rollback record; an interruption describes a torn unit, so there the missing
    outcome is the finding and the kind is not.
    """

    CAPTURE = {
        "unit_id": WORK_UNIT, "captured": True, "boundary": "docs",
        "limits": {"max_files": 2000, "max_total_bytes": 67108864, "max_file_bytes": 8388608},
        "breached": None, "breach_is_a_limit": False, "observed": {"files": 1},
        "reason": "", "rollback_policy": "capture_always_restore_manually",
    }
    ROLLBACK_PERFORMED = {"unit_id": WORK_UNIT, "quarantined": 0, "modified": 1,
                          "recreated": 0, "quarantine_path": "/var/quarantine/rollback"}
    ROLLBACK_UNAVAILABLE = {"unit_id": WORK_UNIT, "reason": "capture_unavailable",
                            "rollback_policy": "capture_always_restore_manually"}

    def insert_entry(self, kind: str, payload: dict, index: int | None = None) -> None:
        """Insert before run/end by default, re-chained, with a non-decreasing timestamp."""
        entries = self.ledger_entries()
        at = len(entries) - 1 if index is None else index
        entries.insert(at, {"kind": kind, "payload": payload,
                            "ts_utc": entries[min(at, len(entries) - 1)]["ts_utc"]})
        self.write_ledger(entries)

    def a2(self, report: dict) -> dict:
        return next(item for item in report["artefacts"] if item["id"] == "A2")

    def test_every_kind_the_kernel_writes_is_declared_and_admitted(self) -> None:
        module = load_verifier_module()
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        for kind in ("run/start", "unit/intent", "unit/skipped", "unit/start",
                     "capture/limits", "unit/outcome", "unit/classified",
                     "unit/interrupted", "rollback/performed", "rollback/unavailable",
                     "run/end"):
            self.assertTrue(module.ledger_kind_allowed(kind, contract), kind)

    # -- A2e: unit/skipped -------------------------------------------------
    def test_unit_skipped_after_its_outcome_is_accepted(self) -> None:
        self.insert_entry("unit/skipped", {"unit_id": WORK_UNIT, "reason": "already completed"})
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        a2 = self.a2(json.loads(proc.stdout))
        self.assertEqual(a2["status"], "PASS", a2)
        self.assertNotIn("ledger_kind_unknown", a2["codes"])

    def test_unit_skipped_before_any_outcome_fails(self) -> None:
        self.insert_entry("unit/skipped", {"unit_id": WORK_UNIT, "reason": "already completed"},
                          index=1)
        self.assert_fails("A2", "skipped_without_outcome")

    def test_unit_skipped_without_a_reason_fails(self) -> None:
        self.insert_entry("unit/skipped", {"unit_id": WORK_UNIT, "reason": ""})
        self.assert_fails("A2", "skipped_reason_missing")

    # -- A2f: unit/interrupted ---------------------------------------------
    def test_unit_interrupted_over_an_open_intent_is_admitted(self) -> None:
        """The gap, not the kind, is the finding: A2 fails on coverage alone."""
        entries = self.ledger_entries()
        ts = entries[1]["ts_utc"]
        kept = [entries[0],
                {"kind": "unit/intent", "ts_utc": ts,
                 "payload": {"unit_id": WORK_UNIT, "recorded_at": ts, "details": {}}},
                {"kind": "unit/interrupted", "ts_utc": ts,
                 "payload": {"unit_id": WORK_UNIT, "status": "interrupted_before_outcome",
                             "reported_at": ts, "note": "cut off"}},
                entries[-1]]
        self.write_ledger(kept)
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        a2 = self.a2(json.loads(proc.stdout))
        self.assertIn("ledger_missing_unit_outcomes", a2["codes"])
        self.assertNotIn("ledger_kind_unknown", a2["codes"])
        self.assertNotIn("interrupted_without_gap", a2["codes"])
        self.assertNotIn("interrupted_status_invalid", a2["codes"])

    def test_unit_interrupted_after_an_outcome_fails(self) -> None:
        self.insert_entry("unit/interrupted", {"unit_id": WORK_UNIT,
                                               "status": "interrupted_before_outcome"})
        self.assert_fails("A2", "interrupted_without_gap")

    def test_unit_interrupted_without_its_status_fails(self) -> None:
        self.insert_entry("unit/interrupted", {"unit_id": WORK_UNIT, "note": "cut off"})
        self.assert_fails("A2", "interrupted_status_invalid")

    # -- A2g: capture/limits -----------------------------------------------
    def test_capture_receipt_is_accepted(self) -> None:
        self.insert_entry("capture/limits", dict(self.CAPTURE))
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.a2(json.loads(proc.stdout))["status"], "PASS")

    def test_capture_refusal_without_a_named_breach_fails(self) -> None:
        self.insert_entry("capture/limits",
                          dict(self.CAPTURE, captured=False, breached=None, reason=""))
        self.assert_fails("A2", "capture_breach_unrecorded")

    def test_capture_receipt_without_limits_fails(self) -> None:
        payload = dict(self.CAPTURE)
        payload.pop("limits")
        self.insert_entry("capture/limits", payload)
        self.assert_fails("A2", "capture_payload_invalid")

    # -- A2h: rollback/* ---------------------------------------------------
    def test_rollback_performed_is_accepted(self) -> None:
        self.insert_entry("rollback/performed", dict(self.ROLLBACK_PERFORMED))
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.a2(json.loads(proc.stdout))["status"], "PASS")

    def test_rollback_performed_without_a_quarantine_path_fails(self) -> None:
        payload = dict(self.ROLLBACK_PERFORMED)
        payload.pop("quarantine_path")
        self.insert_entry("rollback/performed", payload)
        self.assert_fails("A2", "rollback_payload_invalid")

    def test_rollback_unavailable_is_accepted(self) -> None:
        self.insert_entry("rollback/unavailable", dict(self.ROLLBACK_UNAVAILABLE))
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.a2(json.loads(proc.stdout))["status"], "PASS")

    def test_rollback_unavailable_without_a_reason_fails(self) -> None:
        self.insert_entry("rollback/unavailable",
                          dict(self.ROLLBACK_UNAVAILABLE, reason=""))
        self.assert_fails("A2", "rollback_payload_invalid")


if __name__ == "__main__":
    unittest.main(verbosity=2)
