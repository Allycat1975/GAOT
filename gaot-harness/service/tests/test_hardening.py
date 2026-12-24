"""V3 hardening: the six LIVE findings from the hostile review, plus the 500.

Each test class names the defect it pins, so a regression fails with the reason rather
than only a status code. Everything here runs against a throwaway kernel tree — see
``support.kernel_tree`` — because a suite that writes into
``_warehouse/tools/gaot1/runs/`` destroys the evidence it reads.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from service import admission, kernel, ledger as ledger_mod, runs
from service.app import create_app
from service.config import DEFAULT_KERNEL_DIR

from .support import (
    AUTH,
    DRY_UNIT,
    idempotent_headers,
    make_settings,
    poll,
    production_runs_snapshot,
    write_anchor,
    write_manifest,
)

DEAD_PID = 2 ** 22 + 12345          # nothing is listening; runlock.pid_alive says so


# --------------------------------------------------------------------------- fixtures


def write_ledger(run_dir: Path, entries: list[tuple[str, dict]]) -> None:
    """Write a hash-chained ledger exactly as the kernel's durability layer does."""
    run_dir.mkdir(parents=True, exist_ok=True)
    prev = "0" * 64
    lines = []
    for index, (kind, payload) in enumerate(entries, 1):
        ts = f"2026-10-26T00:00:{index:02d}+00:00"
        entry = {"seq": index, "ts_utc": ts, "kind": kind, "payload": payload}
        entry["prev_hash"] = prev
        entry["entry_hash"] = ledger_mod.compute_entry_hash(prev, index, ts, kind, payload)
        prev = entry["entry_hash"]
        lines.append(json.dumps(entry, sort_keys=True))
    (run_dir / "ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def crashed_run(settings, run_id: str, *, manifest: dict, dry_run: bool | None,
                status: str = "exited", pid: int | None = None,
                extra_entries: list[tuple[str, dict]] | None = None) -> Path:
    """A run that died mid-unit: valid chain, no run/end, and a job record.

    This is what a killed dispatch leaves on disk, and what a resume must be able to
    pick up without being told anything it did not record itself.
    """
    run_dir = settings.runs_dir / run_id
    entries: list[tuple[str, dict]] = [(
        "run/start",
        {"manifest_fingerprint": ledger_mod.canonical_fingerprint(manifest),
         "started_at": "2026-10-26T00:00:00+00:00"},
    )]
    entries += extra_entries or [("unit/start", {"unit_id": manifest["units"][0]["work_unit"]})]
    write_ledger(run_dir, entries)
    write_anchor(settings, run_id, run_dir)

    stored = settings.jobs_dir / run_id
    stored.mkdir(parents=True, exist_ok=True)
    (stored / "input_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    job = {"runId": run_id, "status": status, "returnCode": 0,
           "startedAt": "2026-10-26T00:00:00+00:00", "pid": pid}
    if dry_run is not None:
        job["dryRun"] = dry_run
    (stored / "job.json").write_text(json.dumps(job), encoding="utf-8")
    return run_dir


def unit(**overrides) -> dict:
    record = dict(DRY_UNIT)
    record.update(overrides)
    return record


def production_run_text(name: str) -> str:
    """Everything a production run says about itself, as one string; '' when unreadable.

    Used by the hermeticity guard: a run that leaked into ``_warehouse/tools/gaot1/runs/`` under
    some other directory name still carries this test's manifest fingerprint (in ``run/start``)
    and its unit id (in the prompt file name, the ledger and the manifest), so the guard reads
    the run's own words instead of trusting its directory name.
    """
    directory = DEFAULT_KERNEL_DIR / "runs" / name
    chunks: list[str] = []
    for child in ("manifest.json", "ledger.jsonl", "rationale.log"):
        try:
            chunks.append((directory / child).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    if directory.is_dir():
        try:
            chunks.extend(path.name for path in directory.iterdir())
        except OSError:
            pass
    return "\n".join(chunks)


# --------------------------------------------------------------------------- item 1


class ResumeAdmissionTests(unittest.TestCase):
    """LIVE 1 — resume bypassed admission, and a recorded dry run could become real.

    A dry run dispatches nothing, so nothing in it was ever confirmed. Resuming one as
    ``{"dryRun": false}`` therefore spent real budget on work invariant 9 exists to
    refuse — and the resume path never asked admission at all.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v3-resume-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = make_settings(self.tmp)
        self.client = TestClient(create_app(self.settings))
        self.manifest = json.loads(write_manifest(self.tmp).read_text(encoding="utf-8"))

    def _dispatched_anything(self, run_id: str) -> bool:
        log = kernel.log_path(self.settings, run_id)
        job = json.loads((self.settings.jobs_dir / run_id / "job.json").read_text(encoding="utf-8"))
        return log.is_file() or job.get("startedAt") != "2026-10-26T00:00:00+00:00"

    def test_a_recorded_dry_run_cannot_be_resumed_as_a_real_run(self):
        run_id = f"V3-RESUME-DRY-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=True)

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH,
                                    json={"dryRun": False})
        self.assertEqual(response.status_code, 409, response.text)
        body = response.json()
        self.assertEqual(body["error"], "resume_posture_conflict")
        self.assertEqual(body["runId"], run_id)
        self.assertTrue(body["recordedDryRun"])
        self.assertFalse(body["requestedDryRun"])
        self.assertFalse(self._dispatched_anything(run_id),
                         "a refused resume must not have spawned the kernel")

        # The recorded posture still governs when the caller agrees with it.
        again = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH,
                                 json={"dryRun": True})
        self.assertEqual(again.status_code, 200, again.text)
        self.assertTrue(again.json()["dryRun"])

    def test_resume_re_runs_admission_for_a_real_run(self):
        """A real resume re-dispatches units, so invariant 9 applies there too."""
        run_id = f"V3-RESUME-ADMIT-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=False)

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 409, response.text)
        body = response.json()
        self.assertEqual(body["error"], "work_unit_not_confirmed")
        self.assertEqual(body["runId"], run_id)
        self.assertEqual(body["unitsWithoutConfirmedReference"], ["WU-W1-HTTP"])
        self.assertFalse(self._dispatched_anything(run_id))

    def test_resume_admits_a_confirmed_real_run(self):
        registry = self.tmp / "registry.json"
        registry.write_text(json.dumps({"workUnits": [
            {"id": "MYC-V3-1", "confirmed": True, "manifest_unit": unit()}
        ]}), encoding="utf-8")
        settings = make_settings(self.tmp, confirmed_workunits_path=registry)
        client = TestClient(create_app(settings))
        manifest = {"units": [unit(confirmed_workunit_id="MYC-V3-1")]}

        run_id = f"V3-RESUME-OK-{uuid.uuid4().hex[:6]}"
        crashed_run(settings, run_id, manifest=manifest, dry_run=False)

        response = client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["resumed"])
        self.assertEqual(body["admitted"]["confirmedRefs"], ["MYC-V3-1"])
        self.assertEqual(body["admitted"]["origin"]["type"], "resume")

    def test_resume_refuses_an_absolute_boundary_recorded_in_the_run(self):
        """A run directory is not a licence to mkdir outside the repo on resume."""
        hostile = f"C:/gaot-hostile-{uuid.uuid4().hex[:8]}"
        self.assertFalse(Path(hostile).exists())
        manifest = {"units": [unit(boundary=hostile)]}

        run_id = f"V3-RESUME-PATH-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=manifest, dry_run=True)

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(response.status_code, 422, response.text)
        body = response.json()
        self.assertEqual(body["error"], "invalid_manifest")
        self.assertTrue(any("boundary" in p for p in body["problems"]), body["problems"])
        self.assertFalse(Path(hostile).exists(), "resume created a directory outside the repo")
        self.assertFalse(self._dispatched_anything(run_id))


# --------------------------------------------------------------------------- item 2


STUB_ENV_RUNNER = '''#!/usr/bin/env python3
"""Records its own environment and exits. NOT the kernel."""
import json
import os
from pathlib import Path

here = Path(__file__).parent
(here / "child_env.json").write_text(
    json.dumps({key: os.environ[key] for key in sorted(os.environ)}, indent=1),
    encoding="utf-8")
print("stub: environment dumped")
'''


class ChildEnvironmentTests(unittest.TestCase):
    """LIVE 2 — the harness token was copied into every child process.

    ``_child_env`` returned ``dict(os.environ)``, so ``runner.py``, the audit tool and
    the cost meter could each read ``GAOT_HARNESS_TOKEN`` out of their own environment.
    """

    def test_child_env_keeps_what_the_kernel_needs_and_drops_what_it_must_not_have(self):
        base = {
            "GAOT_HARNESS_TOKEN": "s3cret-service-token",
            "GAOT_HARNESS_STATE_DIR": "C:/state",
            "PATH": "/usr/bin",
            "SystemRoot": "C:/Windows",
            "HERMES_MODEL": "deepseek-v4-flash:cloud",
            "OLLAMA_API_KEY": "sk-live-key",
            "AWS_SECRET_ACCESS_KEY": "shhh",
            "SomeToken": "abc",
        }
        env = kernel.child_env(base)
        self.assertNotIn("GAOT_HARNESS_TOKEN", env)
        self.assertNotIn("s3cret-service-token", json.dumps(env))
        self.assertNotIn("GAOT_HARNESS_STATE_DIR", env)
        self.assertNotIn("OLLAMA_API_KEY", env)
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", env)
        self.assertNotIn("SomeToken", env)
        # What the kernel actually reads survives.
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertEqual(env["SystemRoot"], "C:/Windows")
        self.assertEqual(env["HERMES_MODEL"], "deepseek-v4-flash:cloud")
        self.assertEqual(env["PYTHONIOENCODING"], "utf-8")

    def test_a_real_dispatch_does_not_hand_the_token_to_the_child(self):
        tmp = Path(tempfile.mkdtemp(prefix="v3-childenv-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        root = tmp / "stub-kernel"
        (root / "runs").mkdir(parents=True)
        (root / "runner.py").write_text(STUB_ENV_RUNNER, encoding="utf-8")

        settings = make_settings(tmp, kernel_dir=root, token="leaky-token-value")
        client = TestClient(create_app(settings))

        with mock.patch.dict(os.environ, {"GAOT_HARNESS_TOKEN": "leaky-token-value"}):
            response = client.post(
                "/v1/runs",
                headers={"Authorization": "Bearer leaky-token-value",
                         "Idempotency-Key": "v3-child-env"},
                json={"manifest": str(write_manifest(tmp)), "dryRun": True})
        self.assertEqual(response.status_code, 200, response.text)

        dump = root / "child_env.json"
        self.assertTrue(poll(lambda: dump.is_file(), timeout=60), "child never ran")
        text = dump.read_text(encoding="utf-8")
        self.assertNotIn("leaky-token-value", text)
        self.assertNotIn("GAOT_HARNESS_TOKEN", text)
        self.assertIn("PATH", json.loads(text))


# --------------------------------------------------------------------------- item 3


class ManifestPathTests(unittest.TestCase):
    """LIVE 3 — manifest paths were never validated.

    ``runner.py`` does ``boundary.mkdir(parents=True, exist_ok=True)`` before its
    dry-run branch, so ``boundary: "C:/Windows/System32"`` on a ``dryRun: true``
    request created directories during a run that was never meant to touch the disk.
    """

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v3-paths-"))
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _refused(self, **overrides) -> dict:
        before = sorted(p.name for p in self.settings.runs_dir.iterdir())
        response = self.client.post("/v1/runs", headers=idempotent_headers(),
                                    json={"manifest": {"units": [unit(**overrides)]},
                                          "dryRun": True})
        self.assertEqual(response.status_code, 422, response.text)
        body = response.json()
        self.assertEqual(body["error"], "invalid_manifest")
        self.assertTrue(body["problems"])
        self.assertEqual(sorted(p.name for p in self.settings.runs_dir.iterdir()), before,
                         "a refused manifest must not claim a run directory")
        return body

    def test_absolute_boundary_is_refused_before_any_mkdir(self):
        hostile = f"C:/gaot-hostile-{uuid.uuid4().hex[:8]}"
        body = self._refused(boundary=hostile)
        self.assertTrue(any("boundary" in p for p in body["problems"]), body["problems"])
        self.assertFalse(Path(hostile).exists(), "a dry run created a directory outside the repo")

    def test_system32_boundary_is_refused(self):
        self._refused(boundary="C:/Windows/System32",
                      output_file="C:/Windows/System32/x.md")

    def test_posix_absolute_and_traversal_boundaries_are_refused(self):
        for boundary in ("/etc", "\\\\server\\share", "../outside", "docs/../../etc", "..\\..\\etc"):
            with self.subTest(boundary=boundary):
                self._refused(boundary=boundary, output_file="docs/x.md")

    def test_output_file_must_stay_inside_the_boundary(self):
        for output_file in ("../../evil.md", "C:/evil.md", "_warehouse/evil.md", "/tmp/evil.md",
                            "docs/x.md::$DATA"):
            with self.subTest(output_file=output_file):
                body = self._refused(boundary="docs", output_file=output_file)
                self.assertTrue(any("output_file" in p for p in body["problems"]),
                                body["problems"])

    def test_a_relative_boundary_inside_the_repo_is_still_admitted(self):
        response = self.client.post("/v1/runs", headers=idempotent_headers(),
                                    json={"manifest": {"units": [unit()]}, "dryRun": True})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["admitted"]["units"], ["WU-W1-HTTP"])

    def test_validate_manifest_reports_every_bad_path(self):
        problems = admission.validate_manifest({"units": [
            unit(boundary="C:/Windows/System32", output_file="C:/Windows/System32/x.md"),
            unit(work_unit="WU-2", boundary="docs", output_file="docs/../_warehouse/x.md"),
        ]}, self.settings)
        self.assertTrue(any("units[0].boundary" in p for p in problems), problems)
        self.assertTrue(any("units[1].output_file" in p for p in problems), problems)


# --------------------------------------------------------------------------- item 4


class RunLivenessTests(unittest.TestCase):
    """LIVE 4 — a crashed run reported ``running`` forever, so resume was stuck at 409."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v3-live-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = make_settings(self.tmp)
        self.client = TestClient(create_app(self.settings))
        self.manifest = json.loads(write_manifest(self.tmp).read_text(encoding="utf-8"))

    def test_a_running_record_with_a_dead_pid_is_reported_crashed(self):
        run_id = f"V3-CRASHED-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=True,
                    status="running", pid=DEAD_PID)

        body = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(body["status"], "crashed", body)
        self.assertEqual(body["job"]["liveness"]["alive"], False)
        self.assertIn("process is gone", body["job"]["livenessReason"])
        self.assertEqual(runs.run_status(self.settings, run_id)[0], "crashed")

    def test_a_running_record_with_no_pid_is_reported_crashed(self):
        run_id = f"V3-NOPID-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=True,
                    status="running", pid=None)

        body = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(body["status"], "crashed", body)
        self.assertIn("no child pid", body["job"]["livenessReason"])

    def test_a_live_pid_still_reports_running(self):
        run_id = f"V3-ALIVE-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=True,
                    status="running", pid=os.getpid())

        body = self.client.get(f"/v1/runs/{run_id}", headers=AUTH).json()
        self.assertEqual(body["status"], "running", body)
        self.assertTrue(body["job"]["liveness"]["alive"])
        resume = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertEqual(resume.status_code, 409, resume.text)
        self.assertEqual(resume.json()["error"], "run_in_progress")

    def test_a_crashed_run_is_not_refused_as_in_progress(self):
        run_id = f"V3-RESUME-CRASHED-{uuid.uuid4().hex[:6]}"
        crashed_run(self.settings, run_id, manifest=self.manifest, dry_run=True,
                    status="running", pid=DEAD_PID)

        response = self.client.post(f"/v1/runs/{run_id}/resume", headers=AUTH, json={})
        self.assertFalse(response.status_code == 409
                         and response.json().get("error") == "run_in_progress",
                         "a dead pid must not make a run permanently unresumable")
        self.assertEqual(response.status_code, 200, response.text)
        # Let the child finish, so the temp corpus is not still in use at exit.
        ledger = self.settings.runs_dir / run_id / "ledger.jsonl"
        self.assertTrue(
            poll(lambda: ledger.is_file() and '"run/end"' in ledger.read_text(encoding="utf-8"),
                 timeout=120),
            "the resumed run never reached run/end",
        )


# --------------------------------------------------------------------------- item 5


class LedgerRedactionTests(unittest.TestCase):
    """LIVE 5 — the ledger endpoints returned raw entries with provider traffic."""

    ENDPOINT_HOST = "provider.internal.example"
    PROVIDER_ERROR = "upstream 521 api_key=sk-live-9f2c"

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v3-redact-"))
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))
        cls.run_id = f"V3-REDACT-{uuid.uuid4().hex[:6]}"
        details = {
            "role": "security_auditor",
            "provider_receipts": [{"endpoint_host": cls.ENDPOINT_HOST, "status": "error",
                                   "usage": {"total_tokens": 42}}],
            "provider_error": cls.PROVIDER_ERROR,
            "cost_usd": 0.0,
        }
        write_ledger(cls.settings.runs_dir / cls.run_id, [
            ("run/start", {"manifest_fingerprint": "0" * 64,
                           "started_at": "2026-10-26T00:00:00+00:00"}),
            ("unit/start", {"unit_id": "WU-W1-HTTP"}),
            ("unit/outcome", {"unit_id": "WU-W1-HTTP", "outcome": "failed",
                              "details": details}),
        ])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _assert_clean(self, entries: list, blob: str) -> None:
        self.assertEqual(len(entries), 3)
        self.assertNotIn(self.ENDPOINT_HOST, blob)
        self.assertNotIn("sk-live-9f2c", blob)
        details = entries[2]["payload"]["details"]
        self.assertEqual(details["provider_receipts"], "[REDACTED]")
        self.assertEqual(details["provider_error"], "[REDACTED]")
        # Non-secret evidence survives, so the endpoint is still useful.
        self.assertEqual(details["role"], "security_auditor")

    def test_ledger_endpoint_redacts_provider_traffic(self):
        body = self.client.get(f"/v1/runs/{self.run_id}/ledger", headers=AUTH).json()
        self.assertTrue(body["chainValid"], body.get("firstBreakReason"))
        self.assertEqual(body["entryCount"], 3)
        self.assertTrue(body["entriesRedacted"])
        self._assert_clean(body["entries"], json.dumps(body))

    def test_include_ledger_redacts_provider_traffic(self):
        body = self.client.get(f"/v1/runs/{self.run_id}?include_ledger=true",
                               headers=AUTH).json()
        self.assertTrue(body["ledger"]["entriesRedacted"])
        self._assert_clean(body["ledger"]["entries"], json.dumps(body))

    def test_the_run_projection_without_entries_stays_summary_only(self):
        body = self.client.get(f"/v1/runs/{self.run_id}", headers=AUTH).json()
        self.assertNotIn("entries", body["ledger"])


# --------------------------------------------------------------------------- item 6


class HermeticCorpusTests(unittest.TestCase):
    """LIVE 6 — the suite wrote real run directories into the production corpus."""

    def test_settings_default_to_a_throwaway_corpus(self):
        tmp = Path(tempfile.mkdtemp(prefix="v3-hermetic-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        settings = make_settings(tmp)
        production = DEFAULT_KERNEL_DIR / "runs"
        self.assertNotEqual(settings.kernel_dir, DEFAULT_KERNEL_DIR)
        self.assertNotEqual(settings.runs_dir.resolve(), production.resolve())
        self.assertFalse(production.resolve() in settings.runs_dir.resolve().parents,
                         "the test corpus must not live under the production runs tree")
        self.assertTrue(settings.kernel_dir.name.startswith(".gaot1_test_"))

    def test_a_dry_run_writes_only_into_the_temp_corpus(self):
        tmp = Path(tempfile.mkdtemp(prefix="v3-hermetic-run-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        settings = make_settings(tmp)
        client = TestClient(create_app(settings))
        # A unit id unique to this test, so "this run" is identifiable wherever it lands. The
        # shared DRY_UNIT id is used by half the suite, which would make an id-based leak check
        # unable to tell this run from any other.
        unit_id = f"WU-HERMETIC-{uuid.uuid4().hex[:8]}"
        manifest_path = write_manifest(tmp, units=[unit(work_unit=unit_id)])
        before = production_runs_snapshot()

        response = client.post("/v1/runs", headers=idempotent_headers(),
                               json={"manifest": str(manifest_path), "dryRun": True})
        self.assertEqual(response.status_code, 200, response.text)
        run_id = response.json()["runId"]
        run_dir = settings.runs_dir / run_id
        self.assertTrue(
            poll(lambda: (run_dir / "ledger.jsonl").is_file()
                 and "run/end" in (run_dir / "ledger.jsonl").read_text(encoding="utf-8"),
                 timeout=180),
            f"the kernel did not finish the dry run in {run_dir}",
        )
        self.assertTrue((run_dir / "manifest.json").is_file())

        after = production_runs_snapshot()

        # Why this is not "the corpus did not change". `_warehouse/tools/gaot1/runs/` is a live
        # corpus: the CLI, the counterfactual experiments and any concurrently running suite write
        # runs into it while this test is open. `assertEqual(before, after)` therefore reported
        # other processes' legitimate runs as this test's leak, and a guard that cries wolf gets
        # muted. Equality over the whole corpus cannot be a property of a single test.
        #
        # The property that IS this test's own is narrower and still real: no run directory that
        # appeared or changed during the window may carry this test's manifest fingerprint - the
        # value the kernel writes into run/start as `manifest_fingerprint` - or this test's unit
        # id, under ANY directory name. A leak that renames the run (a suffix on collision, a
        # retry, a resume) is invisible to a name check and caught here.
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        fingerprint = ledger_mod.canonical_fingerprint(manifest)
        self.assertNotIn(run_id, after, "this test's run appeared in _warehouse/tools/gaot1/runs/")

        touched = sorted(name for name, stamp in after.items() if before.get(name) != stamp)
        leaked: list[str] = []
        for name in touched:
            text = production_run_text(name)
            if run_id in name or run_id in text or fingerprint in text or unit_id in text:
                leaked.append(f"{name} (run_id={run_id in name or run_id in text}, "
                              f"fingerprint={fingerprint in text}, unit_id={unit_id in text})")
        self.assertEqual(leaked, [],
                         "production runs created or modified during this test carry this "
                         f"test's identity: {leaked}")

    def test_no_test_module_points_a_dispatch_at_the_production_corpus(self):
        """A static guard: no test may bind ``kernel_dir`` to the real kernel tree."""
        markers = ("kernel_dir=DEFAULT_KERNEL_DIR", '"kernel_dir": DEFAULT_KERNEL_DIR')
        offenders = []
        for path in Path(__file__).parent.glob("*.py"):
            if path.name in {Path(__file__).name, "support.py"}:
                continue          # this guard spells the marker; support defines the default
            text = path.read_text(encoding="utf-8")
            if any(marker in text for marker in markers):
                offenders.append(path.name)
        self.assertEqual(offenders, [])


# --------------------------------------------------------------------------- item 7


class BearerTokenTests(unittest.TestCase):
    """7 — a non-ASCII credential raised ``TypeError`` and answered a plain-text 500."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v3-token-"))
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_non_ascii_bearer_value_is_401_not_500(self):
        # Raw header bytes are decoded latin-1 by the server, so "ö" arrives as a
        # non-ASCII str — exactly what hmac.compare_digest refuses.
        response = self.client.get("/v1/health",
                                   headers={"Authorization": "Bearer tökén".encode("latin-1")})
        self.assertEqual(response.status_code, 401, response.text)
        self.assertEqual(response.json()["error"], "unauthorized")
        self.assertEqual(response.headers.get("www-authenticate"), "Bearer")

    def test_non_ascii_scheme_is_401(self):
        response = self.client.get("/v1/health",
                                   headers={"Authorization": "Béarer x".encode("latin-1")})
        self.assertEqual(response.status_code, 401, response.text)

    def test_a_non_ascii_token_matches_byte_for_byte(self):
        settings = make_settings(self.tmp, token="tökén-sëcret")
        client = TestClient(create_app(settings))
        ok = client.get("/v1/health",
                        headers={"Authorization": "Bearer tökén-sëcret".encode("latin-1")})
        self.assertEqual(ok.status_code, 200, ok.text)
        bad = client.get("/v1/health",
                         headers={"Authorization": "Bearer tökén-sëcreX".encode("latin-1")})
        self.assertEqual(bad.status_code, 401, bad.text)


if __name__ == "__main__":
    unittest.main()
