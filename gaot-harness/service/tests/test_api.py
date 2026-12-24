"""Endpoint tests for the harness surface (PRD §5)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from service import ledger as ledger_mod
from service.app import create_app
from service.config import DEFAULT_KERNEL_DIR

from .support import (
    AUTH,
    DRY_UNIT,
    QUESTION_MD,
    REAL_RUN_ID,
    fake_inbox_kernel,
    idempotent_headers,
    kernel_tree,
    make_settings,
    poll,
    write_anchor,
    write_manifest,
)


class AuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="w1-auth-"))
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_health_without_token_is_401(self):
        response = self.client.get("/v1/health")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "unauthorized")
        self.assertEqual(response.headers.get("www-authenticate"), "Bearer")

    def test_wrong_token_is_401(self):
        response = self.client.get("/v1/health", headers={"Authorization": "Bearer nope"})
        self.assertEqual(response.status_code, 401)

    def test_health_with_token_is_200(self):
        response = self.client.get("/v1/health", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn(body["status"], {"ok", "degraded"})
        # Live register: the counts must agree with the audit tool the kernel uses.
        self.assertGreater(body["licenceRegister"]["total"], 0)
        self.assertGreater(body["licenceRegister"]["full"], 0)
        self.assertLessEqual(body["licenceRegister"]["full"], body["licenceRegister"]["total"])
        self.assertGreater(body["budget"]["window"], 0)
        self.assertIsInstance(body["budget"]["used"], int)
        self.assertIn("lastRunAt", body)
        self.assertTrue(body["kernel"]["sha256"])

    def test_unconfigured_token_fails_closed(self):
        settings = make_settings(self.tmp, token=None)
        client = TestClient(create_app(settings))
        response = client.get("/v1/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "service_token_not_configured")


class ReadProjectionTests(unittest.TestCase):
    """Every read endpoint against a copy of a real run."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="w1-read-"))
        source = DEFAULT_KERNEL_DIR / "runs" / REAL_RUN_ID
        if not source.is_dir():
            raise unittest.SkipTest(f"reference run missing: {source}")
        cls.run_dir = cls.tmp / "kernel" / "runs" / REAL_RUN_ID
        cls.run_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, cls.run_dir)
        cls.settings = make_settings(cls.tmp, kernel_dir=cls.tmp / "kernel")
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_ledger_of_a_real_run_is_chain_valid(self):
        response = self.client.get(f"/v1/runs/{REAL_RUN_ID}/ledger", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["runId"], REAL_RUN_ID)
        self.assertTrue(body["chainValid"])
        self.assertIsNone(body["firstBreakSeq"])
        self.assertEqual(body["entryCount"], 4)
        self.assertTrue(body["runEndPresent"])
        self.assertEqual(body["kinds"], ["run/start", "unit/start", "unit/outcome", "run/end"])

    def test_tampered_ledger_is_rejected_with_first_break_seq(self):
        # Distinct run id so the untampered case above is unaffected.
        tampered_id = f"{REAL_RUN_ID}-TAMPERED"
        target = self.tmp / "kernel" / "runs" / tampered_id
        shutil.copytree(self.run_dir, target)
        ledger_path = target / "ledger.jsonl"
        entries = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        entries[2]["payload"]["details"]["cost_usd"] = 99.99
        ledger_path.write_text("\n".join(json.dumps(e, sort_keys=True) for e in entries) + "\n",
                               encoding="utf-8")

        response = self.client.get(f"/v1/runs/{tampered_id}/ledger", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body["chainValid"])
        self.assertEqual(body["firstBreakSeq"], 3)
        self.assertIn("entry_hash", body["firstBreakReason"])

    def test_run_manifest_projection(self):
        response = self.client.get(f"/v1/runs/{REAL_RUN_ID}", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["runId"], REAL_RUN_ID)
        self.assertEqual(body["status"], "finished")
        self.assertFalse(body["manifest"]["dry_run"])
        self.assertEqual(body["manifest"]["units"][0]["outcome"], "completed_unaided")
        self.assertTrue(body["artefacts"]["presence"]["manifest"])
        self.assertTrue(body["artefacts"]["presence"]["ledger"])

    def test_run_manifest_never_leaks_prompt_secrets(self):
        run_id = f"{REAL_RUN_ID}-SECRETS"
        target = self.tmp / "kernel" / "runs" / run_id
        shutil.copytree(self.run_dir, target)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        manifest["units"][0]["api_key"] = "sk-live-should-never-surface"
        manifest["units"][0]["note"] = "token=abc123supersecret"
        (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

        body = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        blob = json.dumps(body)
        self.assertNotIn("sk-live-should-never-surface", blob)
        self.assertNotIn("abc123supersecret", blob)
        self.assertEqual(body["manifest"]["units"][0]["api_key"], "[REDACTED]")
        # Token counts are not secrets and must survive redaction.
        self.assertIn("total_tokens", blob)

    def test_unit_outcome(self):
        response = self.client.get(f"/v1/runs/{REAL_RUN_ID}/units/WU-CLOSURE-PROOF", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "completed_unaided")
        self.assertEqual(body["licence"]["status"], "passed")
        self.assertEqual(body["budget"]["status"], "passed")
        self.assertTrue(body["artifact"]["present"])
        self.assertTrue(body["artifactHash"])
        self.assertTrue(body["session"])

    def test_unit_outcome_unknown_unit_is_404(self):
        response = self.client.get(f"/v1/runs/{REAL_RUN_ID}/units/WU-NOPE", headers=AUTH)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "unit_not_found")

    def test_unknown_run_is_404(self):
        for path in ("/v1/runs/NOPE", "/v1/runs/NOPE/ledger"):
            response = self.client.get(path, headers=AUTH)
            self.assertEqual(response.status_code, 404, path)
            self.assertEqual(response.json()["error"], "run_not_found")

    def test_path_traversal_run_id_is_400(self):
        response = self.client.get("/v1/runs/bad%20id/ledger", headers=AUTH)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "invalid_run_id")

    def test_dot_segments_do_not_escape_the_runs_dir(self):
        response = self.client.get("/v1/runs/..%5C..%5Csecrets/ledger", headers=AUTH)
        self.assertEqual(response.status_code, 400)

    def test_resume_refused_on_a_finished_run(self):
        response = self.client.post(f"/v1/runs/{REAL_RUN_ID}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 409)
        body = response.json()
        self.assertEqual(body["error"], "run_not_resumable")
        self.assertIn("already ended", body["detail"])
        self.assertFalse(body["eligibility"]["eligible"])


class ContractTests(unittest.TestCase):
    """The §5 contract rules: every response carries runId; nothing mutates canonical state."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="w1-contract-"))
        # A copy of the reference run inside this test's own temp corpus.
        kernel = kernel_tree()
        cls.run_dir = kernel / "runs" / REAL_RUN_ID
        source = DEFAULT_KERNEL_DIR / "runs" / REAL_RUN_ID
        if source.is_dir():
            shutil.copytree(source, cls.run_dir)
        cls.settings = make_settings(cls.tmp, kernel_dir=kernel)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_every_response_carries_runid(self):
        responses = [
            self.client.get("/v1/health", headers=AUTH),
            self.client.get("/v1/inbox", headers=AUTH),
            self.client.get(f"/v1/runs/{REAL_RUN_ID}", headers=AUTH),
            self.client.get(f"/v1/runs/{REAL_RUN_ID}/ledger", headers=AUTH),
            self.client.get(f"/v1/runs/{REAL_RUN_ID}/units/WU-CLOSURE-PROOF", headers=AUTH),
            self.client.get("/v1/does-not-exist", headers=AUTH),
            self.client.get("/v1/health"),
        ]
        for response in responses:
            body = response.json()
            self.assertIn("runId", body, f"{response.request.url} -> {body}")
            if response.request.url.path.startswith("/v1/runs/"):
                self.assertEqual(body["runId"], REAL_RUN_ID)

    def test_invalid_body_is_422_with_a_runid(self):
        response = self.client.post("/v1/runs", headers=AUTH, json={"units": 5})
        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertEqual(body["error"], "invalid_request")
        self.assertIn("runId", body)
        self.assertTrue(body["problems"])

    def test_unknown_route_is_404_with_a_runid(self):
        response = self.client.get("/v1/does-not-exist", headers=AUTH)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["runId"], None)

    def test_reads_do_not_touch_the_run_directory(self):
        """A projection read must leave every byte on disk alone."""
        source = self.run_dir
        if not source.is_dir():
            self.skipTest("reference run missing")
        before = {p.name: p.stat().st_mtime_ns for p in source.iterdir() if p.is_file()}
        for path in (f"/v1/runs/{REAL_RUN_ID}", f"/v1/runs/{REAL_RUN_ID}/ledger",
                     f"/v1/runs/{REAL_RUN_ID}/units/WU-CLOSURE-PROOF"):
            self.client.get(path, headers=AUTH)
        after = {p.name: p.stat().st_mtime_ns for p in source.iterdir() if p.is_file()}
        self.assertEqual(before, after)


class AdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="w1-admit-"))
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_non_dry_run_without_confirmed_workunit_is_refused(self):
        before = sorted(p.name for p in self.settings.runs_dir.iterdir())
        response = self.client.post("/v1/runs", headers=idempotent_headers(),
                                    json={"manifest": {"units": [dict(DRY_UNIT)]}})
        self.assertEqual(response.status_code, 409)
        body = response.json()
        self.assertEqual(body["error"], "work_unit_not_confirmed")
        self.assertEqual(body["unitsWithoutConfirmedReference"], ["WU-W1-HTTP"])
        # Nothing was dispatched and nothing was claimed in the temp corpus.
        self.assertEqual(sorted(p.name for p in self.settings.runs_dir.iterdir()), before)

    def test_manifest_path_outside_root_is_refused(self):
        response = self.client.post(
            "/v1/runs", headers=idempotent_headers(),
            json={"manifest": str(DEFAULT_KERNEL_DIR / "workunits.json"), "dryRun": True},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"], "manifest_path_refused")

    def test_invalid_manifest_is_refused(self):
        response = self.client.post("/v1/runs", headers=idempotent_headers(),
                                    json={"manifest": {"units": [{"work_unit": "WU-X"}]}, "dryRun": True})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"], "invalid_manifest")
        self.assertTrue(response.json()["problems"])

    def test_manifest_and_workunitids_together_is_refused(self):
        response = self.client.post("/v1/runs", headers=idempotent_headers(), json={
            "manifest": {"units": [dict(DRY_UNIT)]}, "workUnitIds": ["MYC-1"], "dryRun": True})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "manifest_and_workunitids_both_supplied")

    def test_confirmed_workunit_is_admitted_from_the_registry(self):
        """Admission only — no dispatch, so no kernel run is started."""
        from service import admission

        registry = self.tmp / "registry.json"
        registry.write_text(json.dumps({"workUnits": [
            {"id": "MYC-0001", "confirmed": True, "manifest_unit": dict(DRY_UNIT)}
        ]}), encoding="utf-8")
        settings = make_settings(self.tmp, confirmed_workunits_path=registry)

        resolved = admission.resolve_request(settings, manifest=None,
                                             work_unit_ids=["MYC-0001"], dry_run=False)
        self.assertEqual(resolved["manifest"]["units"][0]["work_unit"], "WU-W1-HTTP")
        self.assertEqual(resolved["confirmedRefs"], ["MYC-0001"])

        # An unconfirmed or unknown id is refused, never invented.
        unconfirmed = self.tmp / "registry_unconfirmed.json"
        unconfirmed.write_text(json.dumps({"workUnits": [
            {"id": "MYC-0002", "confirmed": False, "manifest_unit": dict(DRY_UNIT)}
        ]}), encoding="utf-8")
        settings2 = make_settings(self.tmp, confirmed_workunits_path=unconfirmed)
        with self.assertRaises(admission.AdmissionError) as caught:
            admission.resolve_request(settings2, manifest=None, work_unit_ids=["MYC-0002"], dry_run=False)
        self.assertEqual(caught.exception.code, "work_unit_not_confirmed")

        with self.assertRaises(admission.AdmissionError) as caught:
            admission.resolve_request(settings, manifest=None, work_unit_ids=["MYC-9999"], dry_run=False)
        self.assertEqual(caught.exception.status, 409)


class InboxTests(unittest.TestCase):
    """Each test gets a fresh inbox: the queue is state, so sharing it would couple tests."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="w1-inbox-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kernel = fake_inbox_kernel(self.tmp)
        (self.kernel / "inbox" / "open" / "QUESTION_RUN-X_WU-E1.md").write_text(QUESTION_MD, encoding="utf-8")
        self.client = TestClient(create_app(make_settings(self.tmp, kernel_dir=self.kernel)))

    def test_pending_escalations(self):
        response = self.client.get("/v1/inbox", headers=AUTH)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["pending"], 1)
        item = body["items"][0]
        self.assertEqual(item["runId"], "RUN-X")
        self.assertEqual(item["workUnitId"], "WU-E1")
        self.assertEqual(item["role"], "security_auditor")
        self.assertIn("credentials inventory", item["question"])
        self.assertEqual(item["options"], ["Include it", "Exclude it"])

    def test_answer_by_unknown_id_is_404(self):
        response = self.client.post("/v1/inbox/QUESTION_RUN-X_WU-NOPE/answer", headers=AUTH,
                                    json={"answer": "yes"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "escalation_not_found")

    def test_answer_records_answerer_and_rationale(self):
        response = self.client.post(
            "/v1/inbox/QUESTION_RUN-X_WU-E1/answer", headers=AUTH,
            json={"answer": "Option 1: include it.", "answeredBy": "guardian",
                  "rationale": "the inventory is already public"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["runId"], "RUN-X")
        self.assertEqual(body["status"], "answered")
        self.assertEqual(body["answeredBy"], "guardian")

        # The kernel moved the file; the reply carries the answerer and rationale.
        moved = self.kernel / "inbox" / "answered" / "QUESTION_RUN-X_WU-E1.md"
        self.assertTrue(moved.is_file())
        text = moved.read_text(encoding="utf-8")
        self.assertIn("Option 1", text)
        self.assertIn("Answered by: guardian", text)
        self.assertIn("Rationale: the inventory is already public", text)

        # Audit receipt retained on the service side.
        receipts = (self.tmp / "state" / "inbox_answers.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(receipts), 1)
        self.assertEqual(json.loads(receipts[0])["answeredBy"], "guardian")

    def test_answered_question_leaves_the_pending_queue(self):
        answered = self.client.post(
            "/v1/inbox/QUESTION_RUN-X_WU-E1/answer", headers=AUTH,
            json={"answer": "Option 2: exclude it."},
        )
        self.assertEqual(answered.status_code, 200, answered.text)

        body = self.client.get("/v1/inbox", headers=AUTH).json()
        self.assertEqual(body["runId"], None)
        self.assertEqual(body["pending"], 0)
        self.assertEqual(body["items"], [])
        self.assertEqual(body["answeredPendingRead"], 1)


class RunLifecycleTests(unittest.TestCase):
    """The kernel is actually executed: dry run over HTTP, compared against the CLI."""

    # Run ids must be unique per test invocation. The kernel's runs/ tree persists, so a
    # fixed id would let a previous session's ledger poison this one — and a chain that
    # breaks for that reason says nothing about the service.
    SUFFIX = str(int(time.time()))

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="w1-run-"))
        cls.manifest = write_manifest(cls.tmp)
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _post_dry_run(self) -> dict:
        response = self.client.post("/v1/runs", headers=idempotent_headers(),
                                    json={"manifest": str(self.manifest), "dryRun": True})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["runId"].startswith("HTTP-"))
        self.assertEqual(body["admitted"]["units"], ["WU-W1-HTTP"])
        return body

    def test_http_dry_run_creates_a_run_directory_and_matches_the_cli(self):
        body = self._post_dry_run()
        run_id = body["runId"]
        run_dir = self.settings.runs_dir / run_id
        self.assertIn(str(self.settings.runs_dir), str(run_dir))
        self.assertNotEqual(self.settings.runs_dir, DEFAULT_KERNEL_DIR / "runs")

        self.assertTrue(poll(lambda: run_dir.is_dir(), timeout=60), f"no run dir at {run_dir}")
        self.assertTrue(
            poll(lambda: (run_dir / "manifest.json").is_file() and "run/end" in
                 (run_dir / "ledger.jsonl").read_text(encoding="utf-8"), timeout=120),
            "kernel did not finish the dry run",
        )

        # A dry run is a plan, not an execution: the kernel writes the prompt and the record, and
        # the artefact is refused by `persist_decision` (runner.py:1065; the refusal is the
        # `if dry_run:` branch at runner.py:1094-1095, "dry run: nothing is written"). The old
        # assertion here demanded a `_result.md` for a dry run - correct
        # against the kernel as it was before commit 169b2fd, which did write a "(dry run)"
        # placeholder, and wrong since. Stated as history rather than as something that never
        # happened, because a comment that hides an F3 behaviour change is worse than none.
        for expected in ("ledger.jsonl", "manifest.json", "rationale.log",
                         "WU-W1-HTTP_prompt.md"):
            self.assertTrue((run_dir / expected).is_file(), expected)
        self.assertFalse(
            (run_dir / "WU-W1-HTTP_result.md").exists(),
            "a dry run must not write an artefact: persist_decision refuses it by design")

        http_report = ledger_mod.verify_ledger_file(run_dir / "ledger.jsonl")
        self.assertTrue(http_report["chainValid"])
        self.assertEqual(http_report["kinds"],
                         ["run/start", "unit/intent", "unit/start", "unit/outcome", "run/end"])

        # Same kernel, same shape: run the CLI directly and compare.
        cli_id = f"W1-CLI-{body['runId'].split('-')[-1]}"
        cli = subprocess.run(
            [sys.executable, str(self.settings.kernel_dir / "runner.py"),
             "--manifest", str(self.manifest), "--dry-run", "--run-id", cli_id],
            cwd=str(self.settings.kernel_dir), capture_output=True, text=True, timeout=300,
        )
        # The kernel exits 1 on every dry run: its independent verifier requires
        # dry_run=false, so a dry run always ends BLOCKED. That is kernel behaviour,
        # not a service fault — what matters is that the ledger is complete.
        cli_ledger = self.settings.runs_dir / cli_id / "ledger.jsonl"
        self.assertTrue(cli_ledger.is_file(), cli.stdout[-1500:] + cli.stderr[-1500:])
        cli_report = ledger_mod.verify_ledger_file(cli_ledger)
        self.assertTrue(cli_report["chainValid"])
        self.assertTrue(cli_report["runEndPresent"])
        self.assertIn(cli.returncode, (0, 1), cli.stdout[-800:])

        self.assertEqual(cli_report["kinds"], http_report["kinds"])
        for http_entry, cli_entry in zip(http_report["entries"], cli_report["entries"]):
            self.assertEqual(sorted(http_entry), sorted(cli_entry))
            self.assertEqual(sorted(http_entry["payload"]), sorted(cli_entry["payload"]))
        self.assertEqual(len(http_report["entries"]), len(cli_report["entries"]))

        # "Matches the CLI" is a claim about the whole run directory, not only the ledger, so
        # compare the file sets too. This is the part the old version never checked.
        def _files(directory: Path) -> set[str]:
            return {p.name for p in directory.iterdir() if p.is_file()}

        self.assertEqual(_files(run_dir), _files(self.settings.runs_dir / cli_id))

    def test_run_projection_and_unit_after_dispatch(self):
        body = self._post_dry_run()
        run_id = body["runId"]
        run_dir = self.settings.runs_dir / run_id
        # Poll the terminal FACT, not a proxy. `manifest.json` is written before the service has
        # settled the run's status, so under CPU load this read as 'crashed' while the kernel was
        # still finishing - a false failure that says nothing about the code. `run/end` in the
        # ledger is the fact the service derives the status from.
        self.assertTrue(
            poll(lambda: (run_dir / "ledger.jsonl").is_file()
                 and "run/end" in (run_dir / "ledger.jsonl").read_text(encoding="utf-8"),
                 timeout=180),
            f"the kernel did not finish the dry run in {run_dir}",
        )

        # The supervisor records the child's exit a moment after the kernel writes run/end, and
        # `kernel.reconcile_liveness` (service/kernel.py:324) reports a `running` job whose pid is
        # gone as `crashed` in that gap. Under CPU load that gap is wide enough to be observed,
        # which is what turned this into a flaky failure. `runs.run_status` prefers run/end over a
        # stale job record, so the projection settles; wait for it rather than sampling in the race.
        self.assertTrue(
            poll(lambda: self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()["status"]
                 == "finished", timeout=120),
            "the service never settled the run as finished after the kernel wrote run/end",
        )
        run = self.client.get(f"/v1/runs/{run_id}", headers=AUTH)
        self.assertEqual(run.status_code, 200)
        self.assertEqual(run.json()["runId"], run_id)
        self.assertTrue(run.json()["manifest"]["dry_run"])
        self.assertEqual(run.json()["status"], "finished")

        ledger = self.client.get(f"/v1/runs/{run_id}/ledger", headers=AUTH).json()
        self.assertTrue(ledger["chainValid"])

        unit = self.client.get(f"/v1/runs/{run_id}/units/WU-W1-HTTP", headers=AUTH)
        self.assertEqual(unit.status_code, 200)
        self.assertEqual(unit.json()["outcome"], "dry_run_wiring")
        self.assertEqual(unit.json()["licence"]["status"], "passed")

        # A dry run cannot be resumed: it already recorded run/end.
        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 409)
        self.assertEqual(resume.json()["error"], "run_not_resumable")

    def _prepare_crashed_run(self, run_id: str) -> Path:
        """Build what the kernel leaves behind when a run dies mid-unit."""
        run_dir = self.settings.runs_dir / run_id
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        fingerprint = ledger_mod.canonical_fingerprint(manifest)

        run_dir.mkdir(parents=True, exist_ok=True)
        prev = "0" * 64
        entries = [
            {"seq": 1, "kind": "run/start",
             "payload": {"manifest_fingerprint": fingerprint, "started_at": "2026-10-26T00:00:00+00:00"}},
            {"seq": 2, "kind": "unit/start", "payload": {"unit_id": "WU-W1-HTTP"}},
        ]
        lines = []
        for index, entry in enumerate(entries, 1):
            entry["ts_utc"] = f"2026-10-26T00:00:0{index}+00:00"
            entry["prev_hash"] = prev
            entry["entry_hash"] = ledger_mod.compute_entry_hash(
                prev, entry["seq"], entry["ts_utc"], entry["kind"], entry["payload"])
            prev = entry["entry_hash"]
            lines.append(json.dumps(entry, sort_keys=True))
        (run_dir / "ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        write_anchor(self.settings, run_id, run_dir)

        # The service's own record for the run, so resume keeps the dry-run posture.
        stored = self.tmp / "state" / "runs" / run_id
        stored.mkdir(parents=True, exist_ok=True)
        (stored / "input_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (stored / "job.json").write_text(json.dumps(
            {"runId": run_id, "dryRun": True, "status": "exited", "returnCode": 0,
             "startedAt": "2026-10-26T00:00:00+00:00"}), encoding="utf-8")
        return run_dir

    def test_resume_eligible_run_is_resumed_without_redispatch_cost(self):
        """A crashed-looking run (no run/end) resumes, and only the open unit re-runs."""
        run_id = f"W1-RESUME-PROOF-{self.SUFFIX}"
        run_dir = self._prepare_crashed_run(run_id)

        pre = self.client.get(f"/v1/runs/{run_id}/ledger", headers=AUTH).json()
        self.assertTrue(pre["chainValid"])
        self.assertFalse(pre["runEndPresent"])

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["resumed"])
        self.assertTrue(response.json()["eligibility"]["eligible"])

        self.assertTrue(
            poll(lambda: "run/end" in (run_dir / "ledger.jsonl").read_text(encoding="utf-8"),
                 timeout=120),
            "resumed run did not reach run/end",
        )
        post = self.client.get(f"/v1/runs/{run_id}/ledger", headers=AUTH).json()
        self.assertTrue(post["chainValid"], f"break at seq {post['firstBreakSeq']}: {post['firstBreakReason']}")
        self.assertTrue(post["runEndPresent"])
        self.assertEqual(post["kinds"], ["run/start", "unit/start", "unit/intent",
                                         "unit/start", "unit/outcome", "run/end"])

    def test_resume_refuses_when_posture_is_unknown(self):
        """No job record ⇒ the service cannot prove this was a dry run ⇒ refuse."""
        run_id = f"W1-RESUME-UNKNOWN-{self.SUFFIX}"
        self._prepare_crashed_run(run_id)
        (self.tmp / "state" / "runs" / run_id / "job.json").unlink()

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"], "resume_posture_unknown")
        self.assertIn("dryRun", response.json()["detail"])

    def test_resume_accepts_an_explicit_posture(self):
        run_id = f"W1-RESUME-POSTURE-{self.SUFFIX}"
        run_dir = self._prepare_crashed_run(run_id)
        (self.tmp / "state" / "runs" / run_id / "job.json").unlink()

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH,
                                    json={"dryRun": True})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["dryRun"])
        self.assertTrue(
            poll(lambda: "run/end" in (run_dir / "ledger.jsonl").read_text(encoding="utf-8"),
                 timeout=120),
            "resumed run did not reach run/end",
        )

    def test_resume_refuses_a_changed_manifest(self):
        run_id = f"W1-RESUME-CHANGED-{self.SUFFIX}"
        self._prepare_crashed_run(run_id)

        changed = dict(DRY_UNIT)
        changed["task"] = "a different task than the one the run started with"
        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH,
                                    json={"manifest": {"units": [changed]}})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"], "run_not_resumable")
        self.assertIn("manifest changed", response.json()["detail"])
        self.assertFalse(response.json()["eligibility"]["eligible"])


if __name__ == "__main__":
    unittest.main()
