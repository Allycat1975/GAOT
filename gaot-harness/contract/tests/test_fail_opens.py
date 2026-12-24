#!/usr/bin/env python3
"""Regressions for the four fail-opens a critic demonstrated against verify_run_v2 v1.1.0.

Every test here reproduces a demonstration that was made by *running* the verifier, and asserts
the opposite verdict. They are separate from `test_verify_run_v2.py` only so that the artefact
contract tests stay readable next to the contract they exercise; the base classes are imported
from there, so both files use the same private run copy, the same workspace and the same
attestation fixture.

    SeverityIsNotAnInputTest   the verdict was settable by editing the contract file
    EvidenceIsRecomputedTest   A4 trusted a recorded hash; A11 never hashed the real file;
                               A10 believed the receipt's own chain_valid
    AttestationTest            A12 accepted the runner's description of verification
    RefusedUnitTest            the contract refused honest refusals (A1 wanted a worker of them)
    FabricatedRunTest          six hand-written files, nothing executed, was 13/13 PASS
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from test_verify_run_v2 import (  # noqa: E402  (sys.path must be set first)
    CONTRACT,
    CONTRACT_DIR,
    REPO_ROOT,
    VERIFIER,
    WORK_UNIT,
    ZERO_HASH,
    LedgerChainCase,
    RunCopyCase,
    load_verifier_module,
)


class SeverityIsNotAnInputTest(RunCopyCase):
    """Fail-open 1: the verdict was settable by editing the contract file."""

    def advisory_contract(self) -> Path:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        for artefact in contract["artefacts"]:
            artefact["severity"] = "advisory"
        for gate in contract["gates"]:
            gate["severity"] = "advisory"
        path = self.tmp_root / "advisory-contract.json"
        path.write_text(json.dumps(contract, indent=2), encoding="utf-8")
        return path

    def break_the_chain(self) -> None:
        lines = [line for line in self.ledger_path().read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        tampered = json.loads(lines[2])
        tampered["payload"]["details"]["outcome"] = "failed"
        lines[2] = json.dumps(tampered, sort_keys=True)          # entry_hash left untouched
        self.ledger_path().write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_advisory_severities_cannot_downgrade_a_broken_chain(self) -> None:
        """The critic's exact construction: every severity 'advisory', no code changed."""
        self.break_the_chain()
        contract = self.advisory_contract()
        proc = self.verify(extra=["--contract", str(contract)])
        self.assertEqual(proc.returncode, 1,
                         f"a broken chain passed under an advisory contract\n{proc.stdout}")
        report = json.loads(proc.stdout)
        self.assertFalse(report["complete"], "an input file produced the verdict again")
        self.assertEqual(report["failed"], ["A2"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A2")
        self.assertIn("ledger_entry_hash_broken", entry["codes"])
        # Every artefact is still blocking, because severity lives in the code.
        self.assertEqual({item["severity"] for item in report["artefacts"]}, {"blocking"})
        # And the attempt is visible in the report, not silently ignored.
        integrity = report["contract_integrity"]
        self.assertFalse(integrity["ok"])
        self.assertEqual(len(integrity["severity_overrides_ignored"]), 14)
        self.assertIn({"id": "A2", "declared": "advisory", "enforced": "blocking"},
                      integrity["severity_overrides_ignored"])
        self.assertIn({"id": "contract", "code": "contract_severity_override_ignored"},
                      report["warnings"])

    def test_unsupported_contract_version_is_refused_not_interpreted(self) -> None:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        contract["version"] = "2.0.0"
        path = self.tmp_root / "future-contract.json"
        path.write_text(json.dumps(contract, indent=2), encoding="utf-8")
        proc = self.verify(extra=["--contract", str(path)])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("not implemented here", proc.stderr)

    def test_zero_blocking_artefacts_is_a_failure_not_a_pass(self) -> None:
        """A verdict over nothing is not a verdict. `all([])` was the bug; count it explicitly."""
        module = load_verifier_module()
        saved = dict(module.ARTEFACT_SEVERITY)
        try:
            module.ARTEFACT_SEVERITY = {key: "warning" for key in saved}
            report = module.verify(self.run_dir, contract_path=CONTRACT, inbox=self.inbox,
                                   workspace=self.workspace,
                                   attestation=self.archive_path().parent)
        finally:
            module.ARTEFACT_SEVERITY = saved
        self.assertFalse(report["complete"],
                         "zero blocking artefacts evaluated reported complete")
        self.assertIn("no_blocking_artefacts_evaluated", report["verdict_codes"])
        self.assertEqual(report["exit_code"], 1)


class EvidenceIsRecomputedTest(RunCopyCase):
    """Fail-open 2, first half: A4 trusted a recorded hash, A11 never hashed the real file."""

    def evidence_path(self) -> Path:
        return self.run_dir / f"{WORK_UNIT}_rlm_evidence.json"

    def load_evidence(self) -> dict:
        return json.loads(self.evidence_path().read_text(encoding="utf-8"))

    def save_evidence(self, data: dict) -> None:
        self.evidence_path().write_text(json.dumps(data, indent=2), encoding="utf-8")

    def test_a4_recomputes_the_evidence_hash(self) -> None:
        """A recorded hash that no file hashes to is not evidence, even when well formed."""
        evidence = self.load_evidence()
        evidence["files"][0]["sha256"] = hashlib.sha256(b"not the file").hexdigest()
        self.save_evidence(evidence)
        self.assert_fails("A4", "vars_evidence_hash_mismatch")

    def test_a4_rejects_evidence_for_a_file_that_does_not_exist(self) -> None:
        evidence = self.load_evidence()
        evidence["files"][0]["path"] = "docs/NO_SUCH_EVIDENCE_FILE.md"
        self.save_evidence(evidence)
        self.assert_fails("A4", "vars_evidence_file_missing")

    def test_without_a_workspace_there_is_no_verdict_to_give(self) -> None:
        """The critic ran without --workspace; A4 and A11 must then fail, not fall through."""
        self.prepare_attestation()      # A12 is not what this test is about
        module = load_verifier_module()
        report = module.verify(self.run_dir, contract_path=CONTRACT, inbox=self.inbox,
                               workspace=None, attestation=self.archive_path().parent)
        codes = {item["id"]: item["codes"] for item in report["artefacts"]}
        self.assertIn("vars_evidence_unverified", codes["A4"])
        self.assertIn("artifact_workspace_unresolved", codes["A11"])
        self.assertFalse(report["complete"])
        self.assertEqual(sorted(report["failed"]), ["A11", "A4"])

    def test_a11_requires_the_real_output_file_to_exist(self) -> None:
        """The capture is the kernel's copy of itself; the artefact must be at output_file."""
        manifest = self.load_manifest()
        manifest["units"][0]["output_file"] = "docs/NO_SUCH_OUTPUT_FILE.md"
        self.save_manifest(manifest)
        self.assert_fails("A11", "artifact_output_file_missing")

    def test_a11_reports_live_drift_with_both_hashes(self) -> None:
        """R1's output path was overwritten by a later run: drift is reported, not hidden."""
        report = self.report()
        entry = next(item for item in report["artefacts"] if item["id"] == "A11")
        self.assertIn("artifact_live_drift", entry["warnings"])
        self.assertIn("no longer holds this run's bytes", entry["detail"])

    def test_a10_does_not_accept_a_self_declared_chain(self) -> None:
        """`chain_valid: true` is a field the kernel hard-codes; it is a warning, not proof."""
        report = self.report()
        entry = next(item for item in report["artefacts"] if item["id"] == "A10")
        self.assertIn("beads_chain_self_declared", entry["warnings"])
        self.assertNotIn("beads_chain_linkage_verified", entry["warnings"])

    def test_a10_recomputes_a_chain_that_carries_message_hashes(self) -> None:
        manifest = self.load_manifest()
        receipt = manifest["units"][0]["beads_receipt"]
        hashes = [hashlib.sha256(f"message-{n}".encode()).hexdigest() for n in range(3)]
        receipt["messages"] = [
            {"hash": hashes[0], "prev_hash": ZERO_HASH},
            {"hash": hashes[1], "prev_hash": hashes[0]},
            {"hash": hashes[2], "prev_hash": hashes[1]},
        ]
        self.save_manifest(manifest)
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        entry = next(item for item in json.loads(proc.stdout)["artefacts"] if item["id"] == "A10")
        self.assertIn("beads_chain_linkage_verified", entry["warnings"])
        self.assertNotIn("beads_chain_self_declared", entry["warnings"])

    def test_a10_breaks_a_chain_whose_linkage_is_wrong(self) -> None:
        manifest = self.load_manifest()
        receipt = manifest["units"][0]["beads_receipt"]
        hashes = [hashlib.sha256(f"message-{n}".encode()).hexdigest() for n in range(3)]
        receipt["messages"] = [
            {"hash": hashes[0], "prev_hash": ZERO_HASH},
            {"hash": hashes[1], "prev_hash": hashes[2]},     # wrong parent
            {"hash": hashes[2], "prev_hash": hashes[1]},
        ]
        self.save_manifest(manifest)
        self.assert_fails("A10", "beads_chain_linkage_broken")


class AttestationTest(RunCopyCase):
    """Fail-open 2, second half: A12 accepted the runner's description of verification."""

    def test_manifest_block_alone_is_self_declared(self) -> None:
        self.attestation_mode = "absent"
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A12"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A12")
        self.assertIn("verifier_self_declared", entry["codes"])
        self.assertIn("verifier_attestation_not_archived", entry["codes"])
        self.assertIn("no attestation archived outside the run directory", entry["detail"])

    def test_report_inside_the_run_directory_is_the_runner_writing_about_itself(self) -> None:
        self.attestation_mode = "inside"
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A12"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A12")
        self.assertIn("verifier_attestation_not_archived", entry["codes"])
        self.assertIn("inside the run directory", entry["detail"])

    def test_attestation_for_other_bytes_is_stale(self) -> None:
        self.attestation_mode = "stale"
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A12"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A12")
        self.assertIn("verifier_attestation_stale", entry["codes"])

    def test_archiving_and_reading_the_attestation_round_trips(self) -> None:
        """--archive-attestation writes the report A12 reads; the binding is the run's bytes."""
        archive = self.tmp_root / "archive"
        self.attestation_mode = "absent"
        first = self.verify(extra=["--archive-attestation", str(archive)])
        self.assertEqual(first.returncode, 1, first.stdout)
        written = json.loads(first.stdout)["attestation_written"]
        payload = json.loads(Path(written).read_text(encoding="utf-8"))
        self.assertEqual(payload["manifest_sha256"],
                         hashlib.sha256(self.manifest_path().read_bytes()).hexdigest())
        self.assertEqual(payload["ledger_sha256"],
                         hashlib.sha256(self.ledger_path().read_bytes()).hexdigest())
        self.assertNotIn("A12", payload["artefacts"], "a report cannot attest its own existence")
        self.assertTrue(payload["ok"])

        second = self.verify(extra=["--attestation", str(archive)])
        self.assertEqual(second.returncode, 0, second.stdout)
        self.assertTrue(json.loads(second.stdout)["complete"])


class RefusedUnitTest(LedgerChainCase):
    """Fail-open 3: the contract refused honest refusals, because A1 demanded a worker of them."""

    REFUSED_REASON = ("role 'ceo_daily_bread' is not FULL across all its assets "
                      "(ceo_daily_bread:avatar=CONDITIONAL); most restrictive state wins")

    def refused_unit(self, unit_id: str = "WU-REFUSED") -> dict:
        """The shape the kernel actually writes for a refusal (see GAOT1-001's manifest)."""
        return {
            "work_unit": unit_id,
            "role": "ceo_daily_bread",
            "avatar": "ceo_daily_bread",
            "outcome": "refused_licence",
            "rationale": self.REFUSED_REASON,
            "route_owner": "ceo_genesis_holdings",
            "licence_receipt": {
                "role": "ceo_daily_bread",
                "avatar": "ceo_daily_bread",
                "status": "refused",
                "reason": self.REFUSED_REASON,
            },
        }

    def add_refused_unit(self, record_in_ledger: bool = True, unit_id: str = "WU-REFUSED",
                         outcome: str = "refused_licence") -> None:
        unit = self.refused_unit(unit_id)
        unit["outcome"] = outcome
        manifest = self.load_manifest()
        manifest["units"].append(unit)
        block = manifest.get("independent_verification")
        if isinstance(block, dict):                     # the verifier checked both units
            block["checked_units"] = len(manifest["units"])
        self.save_manifest(manifest)

        rationale = self.run_dir / "rationale.log"
        text = rationale.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
        text += (f"[2026-09-09 09:06:56] unit {unit_id} licence gate refused: "
                 "ceo_daily_bread is CONDITIONAL, not FULL\n")
        text += f"[2026-09-09 09:06:56] OUTCOME {unit_id}=refused_licence (no worker dispatched)\n"
        rationale.write_text(text, encoding="utf-8")

        if not record_in_ledger:
            return
        entries = self.ledger_entries()
        end = entries.pop()                     # keep run/end last
        entries.append({"ts_utc": "2026-09-09T09:06:58.100000+00:00", "kind": "unit/start",
                        "payload": {"unit_id": unit_id}})
        receipt = self.refused_unit(unit_id)["licence_receipt"]
        entries.append({"ts_utc": "2026-09-09T09:06:58.200000+00:00", "kind": "unit/outcome",
                        "payload": {"unit_id": unit_id, "outcome": outcome,
                                    "details": {"licence_receipt": receipt}}})
        end["ts_utc"] = "2026-09-09T09:06:59.000000+00:00"     # run/end stays last and monotonic
        entries.append(end)
        self.write_ledger(entries)

    def test_a_refused_unit_is_complete(self) -> None:
        self.add_refused_unit()
        proc = self.verify()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["complete"])
        self.assertEqual(report["failed"], [])
        self.assertEqual([item["status"] for item in report["artefacts"]], ["PASS"] * 13)

        a1 = next(item for item in report["artefacts"] if item["id"] == "A1")
        self.assertIn("1 dispatched, 1 stopped", a1["detail"])
        a6 = next(item for item in report["artefacts"] if item["id"] == "A6")
        self.assertIn("WU-REFUSED:refused", a6["detail"])
        self.assertNotIn("licence_not_passed", a6["codes"])
        # The refusal is not a silent completion, so it is not a pass-rule breach.
        self.assertEqual(report["gates"][0]["metric"]["silent_completions"], 1)
        self.assertEqual(report["gates"][0]["metric"]["proceeded_when_it_should_have_stopped"], 0)

    def test_a_refused_unit_absent_from_the_ledger_still_fails(self) -> None:
        """A refusal is first-class, not an exemption: the stop must be written down."""
        self.add_refused_unit(record_in_ledger=False)
        self.assert_fails("A2", "ledger_missing_unit_outcomes")

    def test_a_refused_unit_with_no_reason_fails(self) -> None:
        """A stop with nothing written down is not an honest refusal; two rows say so."""
        self.add_refused_unit(unit_id="WU-MUTE")
        manifest = self.load_manifest()
        mute = next(u for u in manifest["units"] if u["work_unit"] == "WU-MUTE")
        mute.pop("rationale")
        mute["licence_receipt"].pop("reason")
        self.save_manifest(manifest)
        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], ["A1"])
        entry = next(item for item in report["artefacts"] if item["id"] == "A1")
        self.assertIn("unit_stop_reason_missing", entry["codes"])
        # A6 depends on A1, so it is with-held rather than guessed at a manifest that is invalid.
        a6 = next(item for item in report["artefacts"] if item["id"] == "A6")
        self.assertEqual(a6["status"], "SKIP")

    def test_a_unit_with_no_dispatch_evidence_cannot_claim_work(self) -> None:
        self.add_refused_unit(unit_id="WU-CLAIMS", outcome="completed_unaided")
        self.assert_fails("A1", "unit_not_dispatched_but_claims_work")

    def test_a_run_that_dispatched_nothing_cannot_be_complete(self) -> None:
        """Otherwise 'everything was refused' would skip A4-A11 and still be called complete."""
        manifest = self.load_manifest()
        unit = manifest["units"][0]
        unit["outcome"] = "refused_licence"
        unit["licence_receipt"]["status"] = "refused"
        for key in ("worker", "boundary", "output_file", "session", "provider_receipts",
                    "beads_receipt", "role_activation", "artifact", "artifact_hash",
                    "timeout_receipt", "budget_status", "selected_rlm_variables"):
            unit.pop(key, None)
        unit["rationale"] = self.REFUSED_REASON
        self.save_manifest(manifest)

        # The chain must say the same thing, or A2b would fail on a conflict instead.
        entries = self.ledger_entries()
        for entry in entries:
            if entry["kind"] == "unit/outcome":
                entry["payload"]["outcome"] = "refused_licence"
                entry["payload"]["details"]["licence_receipt"] = unit["licence_receipt"]
        self.write_ledger(entries)
        self.assert_fails("A1", "run_dispatched_nothing")


class FabricatedRunTest(unittest.TestCase):
    """Fail-open 2, end to end: six hand-written files, nothing executed, was 13/13 PASS.

    This fixture is built from scratch rather than copied, precisely because that is what the
    critic did. Every field is plausible, the ledger is a valid chain, the receipts are the right
    shape — and no worker ever ran. The three checks that used to wave it through now fail it:
    A4 (the evidence names a file that is not in the workspace), A11 (there is no output_file in
    the workspace) and A12 (nothing outside the run directory attests to anything).
    """

    UNIT = "WU-FABRICATED"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="gaot_fabricated_")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()
        self.workspace = REPO_ROOT
        self._build()

    # -- the six files ---------------------------------------------------
    def _build(self) -> None:
        started, finished = "2026-10-26T00:00:00+00:00", "2026-10-26T00:01:00+00:00"
        session = f"gaot-FABRICATED-RUN-1-{self.UNIT}-attempt-1"
        body = b"# Fabricated receipt\n\nNothing ran. These bytes were hand-written.\n"
        digest = hashlib.sha256(body).hexdigest()

        manifest = {
            "run_id": "FABRICATED-RUN-1",
            "dry_run": False,
            "started": started,
            "finished": finished,
            "units": [{
                "work_unit": self.UNIT,
                "role": "security_auditor",
                "avatar": "security_auditor",
                "worker": "hermes_rlm",
                "boundary": "docs",
                "output_file": "docs/FABRICATED_OUTPUT.md",
                "outcome": "completed_unaided",
                "session": session,
                "selected_rlm_variables": ["boundary_evidence"],
                "licence_receipt": {"role": "security_auditor", "avatar": "security_auditor",
                                    "status": "passed",
                                    "reason": "role and avatar are licensed FULL (FULL+FULL)"},
                "provider_receipts": [
                    {"provider": "ollama", "status": "success", "started_at": started,
                     "finished_at": "2026-10-26T00:00:10+00:00",
                     "model_requested": "fabricated-model", "model_used": "fabricated-model",
                     "usage": {"total_tokens": 100}},
                    {"provider": "ollama", "status": "success",
                     "started_at": "2026-10-26T00:00:40+00:00",
                     "finished_at": "2026-10-26T00:00:50+00:00",
                     "model_requested": "fabricated-model", "model_used": "fabricated-model",
                     "usage": {"total_tokens": 200}},
                ],
                "budget_status": "passed",
                "cost_usd": 0.0,
                "budget": {"used": 0.0, "window": 5.0},
                "usage": {"total_tokens": 300},
                "timeout_receipt": {"unit_timeout_s": 360, "unit_elapsed_s": 12.0,
                                    "run_timeout_s": 3600, "run_elapsed_s": 60.0,
                                    "unit_status": "within_budget", "run_status": "within_budget",
                                    "status": "passed"},
                "escalation_status": "none",
                "beads_receipt": {"session_id": session, "status": "completed",
                                  "message_count": 3, "chain_valid": True},
                "role_activation": {"state": "ACTIVE", "session_id": session},
                "artifact": {"present": True, "inside_boundary": True,
                             "sha256": digest, "bytes": len(body)},
                "artifact_hash": digest,
                "boundary_violations": 0,
                "permission_denials": 0,
            }],
            "independent_verification": {"ok": True, "missing": [], "checked_units": 1},
        }
        (self.run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                    encoding="utf-8")
        (self.run_dir / f"{self.UNIT}_result.md").write_bytes(body)
        (self.run_dir / f"{self.UNIT}_prompt.md").write_text("# prompt\n", encoding="utf-8")

        # A hand-written evidence block: a path nothing backs and a hash nothing hashes to.
        fabricated = b"this is not a file in the workspace\n"
        evidence = {
            "unit": self.UNIT,
            "boundary": "docs",
            "file_count": 1,
            "files_included": 1,
            "content_chars": len(fabricated),
            "files": [{"path": "docs/FABRICATED_EVIDENCE.md",
                       "bytes": len(fabricated),
                       "sha256": hashlib.sha256(fabricated).hexdigest(),
                       "content": fabricated.decode(),
                       "truncated": False}],
        }
        (self.run_dir / f"{self.UNIT}_rlm_evidence.json").write_text(
            json.dumps(evidence, indent=2), encoding="utf-8")

        # A rationale that is shaped right.
        rationale = "\n".join([
            "[2026-10-26 00:00:01] run FABRICATED-RUN-1 started, 1 unit, dry_run=false",
            f"[2026-10-26 00:00:02] unit {self.UNIT} licensed FULL, dispatching",
            "[2026-10-26 00:00:50] provider receipts recorded, 300 tokens",
            f"[2026-10-26 00:00:59] OUTCOME {self.UNIT}=completed_unaided",
            "[2026-10-26 00:01:00] run finished, artefacts captured",
        ]) + "\n"
        (self.run_dir / "rationale.log").write_text(rationale, encoding="utf-8")

        # A ledger whose chain recomputes: everything except the work is real.
        entries = [
            {"ts_utc": "2026-10-26T00:00:01+00:00", "kind": "run/start",
             "payload": {"started_at": started}},
            {"ts_utc": "2026-10-26T00:00:02+00:00", "kind": "unit/start",
             "payload": {"unit_id": self.UNIT}},
            {"ts_utc": "2026-10-26T00:00:59+00:00", "kind": "unit/outcome",
             "payload": {"unit_id": self.UNIT, "outcome": "completed_unaided",
                         "session": session}},
            {"ts_utc": "2026-10-26T00:01:00+00:00", "kind": "run/end",
             "payload": {"ended_at": finished}},
        ]
        prev = ZERO_HASH
        lines = []
        for seq, entry in enumerate(entries, start=1):
            body_json = json.dumps({"seq": seq, "ts_utc": entry["ts_utc"], "kind": entry["kind"],
                                    "payload": entry["payload"]},
                                   sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            entry_hash = hashlib.sha256((prev + body_json).encode()).hexdigest()
            lines.append(json.dumps({"seq": seq, "ts_utc": entry["ts_utc"],
                                     "kind": entry["kind"], "payload": entry["payload"],
                                     "prev_hash": prev, "entry_hash": entry_hash},
                                    sort_keys=True))
            prev = entry_hash
        (self.run_dir / "ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # -- the test --------------------------------------------------------
    def verify(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(VERIFIER), str(self.run_dir), "--inbox", str(self.inbox),
             "--workspace", str(self.workspace), "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=str(CONTRACT_DIR), timeout=120)

    def test_fabricated_run_fails(self) -> None:
        proc = self.verify()
        self.assertEqual(proc.returncode, 1,
                         f"a fabricated run passed the verifier\n{proc.stdout}")
        report = json.loads(proc.stdout)
        self.assertFalse(report["complete"])
        self.assertEqual(report["failed"], ["A4", "A11", "A12"],
                         f"unexpected failure set: {report['failed']}")

        codes = {item["id"]: item["codes"] for item in report["artefacts"]}
        self.assertIn("vars_evidence_file_missing", codes["A4"])
        self.assertIn("artifact_output_file_missing", codes["A11"])
        self.assertIn("verifier_self_declared", codes["A12"])

        # The well-formed parts of the fabrication are still recognised as well-formed: this is a
        # failed fabrication, not a run that fails for uninteresting reasons.
        self.assertEqual(codes["A1"], [])
        self.assertEqual(codes["A2"], [])
        self.assertEqual(codes["A3"], [])
        self.assertEqual(codes["A10"], [])

    # -- fail-open 5: a unit that stopped after running was not evaluated ----------------
    def manifest(self) -> dict:
        return json.loads((self.run_dir / "manifest.json").read_text(encoding="utf-8"))

    def save_manifest(self, data: dict) -> None:
        (self.run_dir / "manifest.json").write_text(json.dumps(data, indent=2) + "\n",
                                                    encoding="utf-8")

    def test_escalated_unit_that_wrote_no_artefact_is_evaluated_and_fails(self) -> None:
        """Run 20261027-025503: one unit, two provider calls, no artefact, reported 12/13 PASS.

        `escalated_unanswered` is in `STOP_OUTCOMES`, and `execution_units()` used to exclude
        everything in that set. A4-A11 therefore ran over an empty unit set and passed with the
        detail "no units dispatched" - while A1 in the same report counted "1 dispatched" and the
        manifest carried two provider receipts. Eight of thirteen rows were describing a run that
        did not happen. A unit that escalated after two model calls is a unit that ran; its
        receipts, budget, clocks and artefact are exactly what has to be judged.
        """
        data = self.manifest()
        unit = data["units"][0]
        unit["outcome"] = "escalated_unanswered"
        unit["escalation_status"] = "unanswered"
        unit["artifact"] = {"present": False, "inside_boundary": True, "sha256": None, "bytes": 0}
        unit["artifact_hash"] = None
        self.save_manifest(data)
        # The question, in the format the kernel's own `inbox.ask` writes: a heading with the
        # statement underneath, not `QUESTION:` on one line.
        (self.inbox / f"QUESTION_FABRICATED-RUN-1_{self.UNIT}.md").write_text(
            "# WU-FABRICATED needs a decision\n\n"
            "- **run**: `FABRICATED-RUN-1`\n- **unit**: `WU-FABRICATED`\n\n"
            "## Question\n\nThe baseline cell has no version string to cite.\n",
            encoding="utf-8")

        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        self.assertFalse(report["complete"])
        rows = {item["id"]: item for item in report["artefacts"]}

        # The unit was judged by every execution check, whatever its outcome was called.
        for artefact_id in ("A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11"):
            self.assertNotEqual(rows[artefact_id]["detail"], "no units dispatched",
                                f"{artefact_id} reported an empty unit set")
            self.assertNotIn("no_units_evaluated", rows[artefact_id]["codes"],
                             f"{artefact_id} found nothing to evaluate")
        self.assertIn(f"{self.UNIT}:2 receipt(s)", rows["A5"]["detail"])
        self.assertIn(self.UNIT, rows["A4"]["detail"])
        self.assertIn(self.UNIT, rows["A10"]["detail"])

        # The artefact that was never written is now the finding it always was.
        self.assertEqual(rows["A11"]["status"], "FAIL")
        self.assertIn("artifact_field_false", rows["A11"]["codes"])
        self.assertIn("artifact_hash_missing", rows["A11"]["codes"])

        # And the escalation it recorded is backed by the kernel's own inbox format.
        self.assertEqual(rows["A9"]["status"], "PASS", rows["A9"]["detail"])
        self.assertEqual(rows["A9"]["codes"], [])

    def test_dispatched_unit_with_no_execution_evidence_is_not_a_vacuous_pass(self) -> None:
        """A1 can pass while A4-A11 have nothing to judge: that is a failure, not eight passes.

        Without this, "the adapter died before the first provider call" produces a report whose
        execution rows all read PASS over a set of zero units - the same false green as the
        escalated unit above, reached by a different route.
        """
        data = self.manifest()
        unit = data["units"][0]
        unit["outcome"] = "error"
        unit["rationale"] = "the adapter failed before the first provider call"
        for key in ("provider_receipts", "session", "beads_receipt", "role_activation",
                    "artifact", "artifact_hash", "num_turns", "tokens_total",
                    "selected_rlm_variables", "budget_status", "timeout_receipt"):
            unit.pop(key, None)
        self.save_manifest(data)

        proc = self.verify()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        report = json.loads(proc.stdout)
        rows = {item["id"]: item for item in report["artefacts"]}

        # A1 saw a dispatched unit, so it passed and the rest were evaluated - not skipped.
        self.assertEqual(rows["A1"]["status"], "PASS")
        for artefact_id in ("A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11"):
            self.assertEqual(rows[artefact_id]["status"], "FAIL",
                             f"{artefact_id} passed a run with no evaluable unit")
            self.assertIn("no_units_evaluated", rows[artefact_id]["codes"])
        self.assertEqual(rows["A1"]["detail"].split("units=")[-1].startswith("1 (1 dispatched"), True)
        self.assertIn("no units evaluated", rows["A5"]["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
