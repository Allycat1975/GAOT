"""F1 — ``POST /v1/runs`` is idempotent and locked (PRD §5 contract rules 3 and 4).

The defect these tests exist for: ``run_id`` was second-granular and the run
directory was created with ``mkdir(exist_ok=True)``. Two submissions in the same
second were handed the same directory; the second run opened ``rationale.log``
with mode ``"w"``, rewrote ``manifest.json`` and appended its entries to the same
``ledger.jsonl`` — so the first run's evidence was destroyed and what remained
verified as one honest chain. Every test below fails on that code.
"""

from __future__ import annotations

import json
import secrets
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from service import idempotency, ledger as ledger_mod, runlock
from service.app import create_app

from .support import AUTH, idempotent_headers, make_settings, poll, write_manifest


class _RunFixture(unittest.TestCase):
    """One app, one temp state dir, one admitted manifest. Dry runs only ($0.00)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="f1-idem-"))
        cls.manifest = write_manifest(cls.tmp)
        cls.settings = make_settings(cls.tmp)
        cls.client = TestClient(create_app(cls.settings))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- probes. The service's own state dir is per-test, so it is not polluted by
    # --- anything another test (or another agent) writes into the shared runs/ tree.
    def jobs(self) -> set[str]:
        root = self.settings.jobs_dir
        return {p.name for p in root.iterdir() if p.is_dir()} if root.is_dir() else set()

    def body(self, **overrides) -> dict:
        payload = {"manifest": str(self.manifest), "dryRun": True}
        payload.update(overrides)
        return payload

    def post(self, key: str, client: TestClient | None = None, **overrides):
        return (client or self.client).post(
            "/v1/runs", headers=idempotent_headers(key), json=self.body(**overrides)
        )

    def await_run_end(self, run_id: str, timeout: float = 180) -> Path:
        run_dir = self.settings.runs_dir / run_id
        ledger = run_dir / "ledger.jsonl"
        self.assertTrue(
            poll(lambda: ledger.is_file() and '"run/end"' in ledger.read_text(encoding="utf-8"),
                 timeout=timeout),
            f"kernel never finished {run_id}",
        )
        return run_dir

    def assert_one_intact_ledger(self, run_id: str) -> dict:
        run_dir = self.await_run_end(run_id)
        report = ledger_mod.verify_ledger_file(run_dir / "ledger.jsonl")
        self.assertTrue(report["chainValid"], f"{run_id} chain broken")
        self.assertEqual(report["kinds"],
                         ["run/start", "unit/intent", "unit/start", "unit/outcome", "run/end"])
        # runner.py writes run/end (dur.finish()) *before* it writes manifest.json, so a
        # reader that waits for run/end can catch the manifest mid-write. Poll for a
        # parseable copy instead of assuming an ordering the kernel does not guarantee.
        def readable_manifest():
            try:
                return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None

        manifest = poll(readable_manifest, timeout=60)
        self.assertIsNotNone(manifest, f"{run_id} manifest.json never became readable")
        self.assertEqual(manifest["run_id"], run_id,
                         "the run directory's manifest belongs to another run")
        rationale = (run_dir / "rationale.log").read_text(encoding="utf-8")
        self.assertIn(run_id, rationale)
        return report


class IdempotencyKeyTests(_RunFixture):
    def test_a_request_without_a_key_is_refused_and_starts_nothing(self):
        before = self.jobs()
        response = self.client.post("/v1/runs", headers=AUTH, json=self.body())
        self.assertEqual(response.status_code, 400, response.text)
        body = response.json()
        self.assertEqual(body["error"], "idempotency_key_required")
        self.assertIn("runId", body)
        self.assertIsNone(body["runId"])
        self.assertEqual(self.jobs() - before, set())

    def test_same_key_twice_is_one_run_and_the_second_answer_is_a_replay(self):
        key = f"f1-{secrets.token_hex(6)}"
        before = self.jobs()

        first = self.post(key)
        self.assertEqual(first.status_code, 200, first.text)
        run_id = first.json()["runId"]
        self.assertFalse(first.json()["idempotent_replay"])

        second = self.post(key)
        self.assertEqual(second.status_code, 200, second.text)
        replay = second.json()
        self.assertEqual(replay["runId"], run_id, "a repeat must return the original runId")
        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(replay["admitted"], first.json()["admitted"])

        # Exactly one dispatch, one run directory, one ledger.
        self.assertEqual(self.jobs() - before, {run_id})
        self.assert_one_intact_ledger(run_id)

    def test_the_same_key_with_a_different_body_is_refused(self):
        key = f"f1-{secrets.token_hex(6)}"
        before = self.jobs()
        first = self.post(key)
        self.assertEqual(first.status_code, 200, first.text)

        different = self.post(key, escalationWait=60)
        self.assertEqual(different.status_code, 409, different.text)
        body = different.json()
        self.assertEqual(body["error"], "idempotency_key_reuse")
        self.assertEqual(body["runId"], first.json()["runId"])
        self.assertEqual(self.jobs() - before, {first.json()["runId"]})

    def test_a_refused_submission_does_not_burn_the_key(self):
        """Nothing was dispatched, so the key is free for the corrected request."""
        key = f"f1-{secrets.token_hex(6)}"
        refused = self.client.post("/v1/runs", headers=idempotent_headers(key),
                                   json={"manifest": {"units": [{"work_unit": "WU-X"}]},
                                         "dryRun": True})
        self.assertEqual(refused.status_code, 422, refused.text)
        self.assertEqual(refused.json()["error"], "invalid_manifest")

        after = self.post(key)
        self.assertEqual(after.status_code, 200, after.text)
        self.assertFalse(after.json()["idempotent_replay"])
        self.assert_one_intact_ledger(after.json()["runId"])

    def test_the_key_survives_a_service_restart(self):
        key = f"f1-restart-{secrets.token_hex(6)}"
        before = self.jobs()
        first = self.post(key)
        self.assertEqual(first.status_code, 200, first.text)
        run_id = first.json()["runId"]

        # A new app over the same state dir is what a restart looks like: no in-memory
        # state survives, only what is on disk. The retry must still find its run.
        restarted = TestClient(create_app(make_settings(self.tmp)))
        replay = restarted.post("/v1/runs", headers=idempotent_headers(key), json=self.body())
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertTrue(replay.json()["idempotent_replay"])
        self.assertEqual(replay.json()["runId"], run_id)
        self.assertEqual(self.jobs() - before, {run_id})

        stored = json.loads(self.settings.idempotency_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["keys"][key]["runId"], run_id)
        self.assertEqual(stored["keys"][key]["state"], idempotency.STATE_STARTED)


class RunIdCollisionTests(_RunFixture):
    def test_two_keys_in_the_same_second_are_two_runs(self):
        """The live version of the defect: two submissions, one second, two ledgers."""
        before = self.jobs()
        first = self.post(f"f1-a-{secrets.token_hex(4)}")
        second = self.post(f"f1-b-{secrets.token_hex(4)}")
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)

        run_ids = {first.json()["runId"], second.json()["runId"]}
        self.assertEqual(len(run_ids), 2)
        self.assertEqual(self.jobs() - before, run_ids)
        for run_id in run_ids:
            self.assert_one_intact_ledger(run_id)

    def test_a_colliding_generated_id_is_suffixed_and_never_reuses_the_directory(self):
        """Deterministic form of the same collision: the generator returns one id twice."""
        # Unique per invocation: the runs/ tree persists, and a base that already
        # exists would make the first claim collide before the test starts.
        base = f"HTTP-{time.strftime('%Y%m%d-%H%M%S')}-f1c{secrets.token_hex(2)}"
        key_a = f"f1-c-{secrets.token_hex(4)}"
        key_b = f"f1-d-{secrets.token_hex(4)}"
        before = self.jobs()

        with mock.patch("service.app.new_run_id", return_value=base):
            first = self.post(key_a)
            second = self.post(key_b)

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        first_id = first.json()["runId"]
        second_id = second.json()["runId"]
        self.assertEqual(first_id, base)
        self.assertNotEqual(second_id, base, "the same directory was handed out twice")
        self.assertTrue(second_id.startswith(f"{base}-"), second_id)

        # Two distinct directories, neither having overwritten the other.
        self.assertEqual(self.jobs() - before, {first_id, second_id})
        for run_id in (first_id, second_id):
            self.assert_one_intact_ledger(run_id)
        self.assertNotEqual(
            (self.settings.runs_dir / first_id / "rationale.log").read_text(encoding="utf-8"),
            (self.settings.runs_dir / second_id / "rationale.log").read_text(encoding="utf-8"),
        )


class RunLockTests(_RunFixture):
    def test_a_start_against_a_run_in_flight_is_refused_with_409(self):
        run_id = f"HTTP-F1-LOCKED-{secrets.token_hex(3)}"
        lock = runlock.RunLock(self.settings, run_id).acquire()
        try:
            response = self.post(f"f1-lock-{secrets.token_hex(4)}", runId=run_id)
        finally:
            lock.release()

        self.assertEqual(response.status_code, 409, response.text)
        body = response.json()
        self.assertEqual(body["error"], "run_in_progress")
        self.assertEqual(body["runId"], run_id)
        self.assertTrue(body["holder"]["pid"])
        self.assertFalse((self.settings.runs_dir / run_id).exists(),
                         "a refused start must not claim the run directory")

    def test_a_run_id_in_use_that_is_not_running_is_run_id_exists_not_in_progress(self):
        run_id = f"HTTP-F1-TAKEN-{secrets.token_hex(3)}"
        (self.settings.runs_dir / run_id).mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, self.settings.runs_dir / run_id, True)

        response = self.post(f"f1-taken-{secrets.token_hex(4)}", runId=run_id)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["error"], "run_id_exists")

    def test_the_lock_is_held_for_the_life_of_the_run_and_released_on_exit(self):
        """The lock is not a request-scoped mutex: it outlives the HTTP call."""
        run_id = f"HTTP-F1-HELD-{secrets.token_hex(3)}"
        captured: dict = {}

        def fake_start(_settings, *, run_id, **kwargs):
            captured["on_exit"] = kwargs.get("on_exit")
            return {"runId": run_id, "status": "running", "pid": 4242, "returnCode": None,
                    "logPath": None, "error": None}

        with mock.patch("service.kernel.start_run", side_effect=fake_start):
            response = self.post(f"f1-held-{secrets.token_hex(4)}", runId=run_id)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(runlock.is_held(self.settings, run_id),
                        "the request returned but dropped the lock")

        # A second submission for the same run must be refused *while* it is in flight,
        # and named as in-flight rather than merely "directory exists".
        clash = self.post(f"f1-held-{secrets.token_hex(4)}", runId=run_id)
        self.assertEqual(clash.status_code, 409, clash.text)
        self.assertEqual(clash.json()["error"], "run_in_progress")

        self.assertIsNotNone(captured.get("on_exit"))
        captured["on_exit"]()
        self.assertFalse(runlock.is_held(self.settings, run_id))
        # The claim was never dispatched, so the empty directory is not evidence.
        from service import kernel as kernel_mod

        kernel_mod.discard_run_dir(self.settings.runs_dir / run_id)

    def test_a_racing_pair_of_submissions_cannot_both_dispatch(self):
        """Two threads, one run id, one directory: exactly one may dispatch."""
        run_id = f"HTTP-F1-RACE-{secrets.token_hex(3)}"
        results: list = []
        barrier = threading.Barrier(2)

        def submit(key: str) -> None:
            barrier.wait()
            results.append(self.post(key, runId=run_id))

        threads = [threading.Thread(target=submit,
                                    args=(f"f1-race-{secrets.token_hex(4)}",))
                   for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(120)

        self.assertEqual(len(results), 2)
        self.assertEqual(sorted(r.status_code for r in results), [200, 409],
                         [r.text for r in results])
        refused = next(r for r in results if r.status_code == 409)
        # Which refusal depends on how far the winner got; both are refusals, and the
        # precise code for each ordering is pinned by the tests above.
        self.assertIn(refused.json()["error"], {"run_in_progress", "run_id_exists"})
        self.assert_one_intact_ledger(run_id)
        self.assertEqual(len([n for n in self.jobs() if n == run_id]), 1)

    def test_a_real_dispatch_releases_its_lock_when_the_child_exits(self):
        response = self.post(f"f1-exit-{secrets.token_hex(4)}")
        self.assertEqual(response.status_code, 200, response.text)
        run_id = response.json()["runId"]
        self.await_run_end(run_id)
        self.assertTrue(poll(lambda: not runlock.is_held(self.settings, run_id), timeout=60),
                        "the run finished but its lock is still held")
        self.assertFalse((self.settings.locks_dir / f"{run_id}.lock").exists())


class StoreTests(unittest.TestCase):
    """The registry's own contract, without an HTTP request in the way."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="f1-store-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = make_settings(self.tmp)
        self.store = idempotency.IdempotencyStore(self.settings)

    def test_a_second_claim_of_an_open_key_is_refused_not_queued(self):
        self.assertIsNone(self.store.claim("k1", "fingerprint-a"))
        with self.assertRaises(idempotency.KeyInProgress):
            self.store.claim("k1", "fingerprint-a")

    def test_a_completed_key_replays_and_a_changed_body_is_key_reuse(self):
        self.assertIsNone(self.store.claim("k2", "fingerprint-a"))
        self.store.complete("k2", "HTTP-X", {"runId": "HTTP-X"})

        replay = self.store.claim("k2", "fingerprint-a")
        self.assertEqual(replay["runId"], "HTTP-X")
        with self.assertRaises(idempotency.KeyReuse):
            self.store.claim("k2", "fingerprint-b")

    def test_an_abandoned_claim_frees_the_key(self):
        self.assertIsNone(self.store.claim("k3", "fingerprint-a"))
        self.assertTrue(self.store.abandon("k3"))
        self.assertIsNone(self.store.claim("k3", "fingerprint-b"))


class LockFileTests(unittest.TestCase):
    """The lock file itself: stale reclaim, and the registry failing closed."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="f1-lock-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = make_settings(self.tmp)

    def test_a_lock_left_by_a_dead_process_is_reclaimed(self):
        run_id = f"HTTP-F1-DEAD-{secrets.token_hex(3)}"
        path = runlock.lock_path(self.settings, run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"runId": run_id, "pid": 2 ** 22 + 12345,
                                    "acquiredAt": "2026-01-01T00:00:00+00:00"}),
                        encoding="utf-8")
        self.assertFalse(runlock.pid_alive(2 ** 22 + 12345))

        lock = runlock.RunLock(self.settings, run_id).acquire()
        try:
            self.assertTrue(runlock.is_held(self.settings, run_id))
        finally:
            lock.release()
        self.assertFalse(path.exists())

    def test_an_unreadable_registry_is_an_error_not_an_empty_one(self):
        """Forgetting every key would re-dispatch work; fail closed instead."""
        store = idempotency.IdempotencyStore(self.settings)
        self.settings.ensure_dirs()
        self.settings.idempotency_path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(idempotency.StoreBusy):
            store.lookup("any-key")


if __name__ == "__main__":
    unittest.main()
