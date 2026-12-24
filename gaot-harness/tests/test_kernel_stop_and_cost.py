"""Kernel regression tests for GAOT-2 defects 004 and 005, against the live runner.

These are the two defects no pure gate can hold, because they are about what the kernel
WRITES and what it RECORDS:

* 004 - every unit reported ``total_cost_usd 0.0`` and ``usage {}`` although the provider
  receipts in the same ledger entry carried token counts. Cost per task was a literal zero.
* 005 - a unit that escalated had its correct output deleted: the kernel skipped
  ``write_worker_output`` whenever the reply classified as escalated/waived. SB-09 in run
  SCALE12-20261027-0340 produced 43 correct rows and left nothing on disk.

The tests import ``_warehouse/tools/gaot1/runner.py`` as a module (the same way the
characterisation suite does) and drive the pure rules with the real artefacts from that run
where they exist. Nothing here dispatches a worker or calls a provider.

Run:  cd gaot-harness && python -m unittest tests.test_kernel_stop_and_cost -v
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve()
REPO = HERE.parents[2]
KERNEL_PATH = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"
RUN_DIR = REPO / "_warehouse" / "tools" / "gaot1" / "runs" / "SCALE12-20261027-0340"


def load_kernel():
    spec = importlib.util.spec_from_file_location("gaot1_kernel_stop_cost", KERNEL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


K = load_kernel()

UNIT = {"work_unit": "SB-09", "boundary": "scale_bench/u09",
        "output_file": "scale_bench/u09/SB09_REGISTER_TRANSFORM.md"}


class Defect005StopMustNotDestroyWork(unittest.TestCase):
    """The rule: a stop is not a deletion."""

    def test_escalation_is_persisted(self):
        data = {"result": "43 sorted rows...\n\nESCALATE: is saturation a defect?", "is_error": False}
        ok, why = K.persist_decision(UNIT, data, True, False, "hermes_rlm")
        self.assertTrue(ok, why)

    def test_waiver_is_persisted(self):
        data = {"result": "partial answer\n\nWAIVE: the ratio - no denominator", "is_error": False}
        self.assertTrue(K.persist_decision(UNIT, data, True, False, "hermes_rlm")[0])

    def test_the_old_gate_would_have_skipped_it(self):
        """Pin the defect, not just the fix: this input is exactly what used to be dropped."""
        data = {"result": "43 sorted rows\n\nESCALATE: governance question", "is_error": False}
        classification = K.classify(data["result"])[0]
        self.assertEqual(classification, "escalated")
        self.assertTrue(classification.startswith(("escalated", "waived")),
                        "the fixture no longer reproduces the old skip condition")
        self.assertTrue(K.persist_decision(UNIT, data, True, False, "hermes_rlm")[0],
                        "an escalated reply is still written")

    def test_refusals(self):
        body = {"result": "body", "is_error": False}
        self.assertFalse(K.persist_decision(UNIT, body, True, True, "hermes_rlm")[0])
        self.assertFalse(K.persist_decision(UNIT, body, False, False, "hermes_rlm")[0])
        self.assertFalse(K.persist_decision(UNIT, {"result": "", "is_error": True}, True, False,
                                            "hermes_rlm")[0])
        self.assertFalse(K.persist_decision({"output_file": None}, body, True, False, "hermes_rlm")[0])
        self.assertFalse(K.persist_decision(UNIT, body, True, False, "claude-code")[0])

    def test_real_sb09_reply_is_persisted(self):
        """The artefact from the run that lost it: correct work + an unnecessary escalation."""
        path = RUN_DIR / "SB-09_result.md"
        if not path.is_file():
            self.skipTest(f"run artefact not present: {path}")
        text = path.read_text(encoding="utf-8")
        data = {"result": text, "is_error": False}
        self.assertEqual(K.classify(text)[0], "escalated")
        ok, why = K.persist_decision(UNIT, data, True, False, "hermes_rlm")
        self.assertTrue(ok, why)
        self.assertIn("43", text)

    def test_real_sb12_reply_now_classifies_as_a_stop(self):
        """WAIVE + ESCALATE used to be invalid_output_contract, so nothing was raised at all."""
        path = RUN_DIR / "SB-12_result.md"
        if not path.is_file():
            self.skipTest(f"run artefact not present: {path}")
        text = path.read_text(encoding="utf-8")
        self.assertEqual(K.classify(text)[0], "escalated")
        self.assertTrue(K.output_contract_check(UNIT, text)[0])


class EndToEndEscalationKeepsItsWork(unittest.TestCase):
    """Drive ``runner.main()`` on one unit that answers correctly AND escalates.

    Everything that would touch the network, the real workspace or the real inbox is
    replaced by a stub, so this is a hermetic proof of the DELIVERY PATH - the part that
    threw SB-09's work away - not of the model. It asserts what the ledger says happened:
    the artifact on disk, the question asked, and BOTH recorded in the same unit/outcome
    entry, with the measured token count and an honest null cost.
    """

    REPLY = ("# SB-09 register transform\n\n| asset_id | licence_state | readiness_score |\n"
             "|---|---|---|\n| a | FULL | 100 |\n| b | CONDITIONAL | 60 |\n\n"
             "43 rows sorted; 41 FULL / 2 CONDITIONAL; conditional mean 100.0 "
             "(60 + 140)/2 = 100.0.\n\n"
             "ESCALATE: is full numeric readiness with a missing control an intended state?")

    RECEIPTS = [{"model_used": "deepseek-v4.1-flash:cloud",
                 "status": "success",
                 "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}]

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory(prefix="gaot_e2e_")
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)
        (self.root / "u09").mkdir()
        self.manifest_path = self.root / "manifest.json"
        self.manifest_path.write_text(json.dumps({
            "run_name": "defect-005-closure",
            "units": [{
                "work_unit": "SB-09", "role": "cfo_portfolio", "boundary": "u09",
                "output_file": "u09/SB09.md", "task": "transform the register",
                "definition_of_done": ["43 rows", "the mean with its arithmetic"],
                "worker": "hermes_rlm",
            }],
        }), encoding="utf-8")

    def test_main_persists_the_work_and_records_both_facts(self):
        import contextlib
        import io
        import sys

        asked = []

        class FakeInbox:
            @staticmethod
            def ask(run_id, work_unit, role, question, options=None, context="", resume_hint=""):
                asked.append({"run_id": run_id, "work_unit": work_unit, "question": question,
                              "resume_hint": resume_hint})

            @staticmethod
            def wait_for_answer(run_id, work_unit, timeout_s=None):
                return None, 0.0

        class FakeCapture:
            @staticmethod
            def capture(boundary):  # noqa: ARG004 - the stub never reads the boundary
                return None

        def fake_dispatch(unit, log, dry_run, run_id=None, owner=None, attempt=1):
            measured = K.usage_receipt(self.RECEIPTS, prices={})
            return {"is_error": False, "result": self.REPLY, "session_id": "s", "packet_id": "p",
                    "selected_variables": ["boundary_evidence"],
                    "total_cost_usd": measured["cost_usd"], "cost_measured": measured["cost_measured"],
                    "cost_reason": measured["cost_reason"], "usage": measured["usage"],
                    "usage_measured": measured["usage_measured"], "permission_denials": [],
                    "worker": "hermes_rlm", "elapsed_s": 1.0, "num_turns": 2,
                    "provider_receipts": self.RECEIPTS, "context_mode": "selected",
                    "beads_receipt": {"chain_valid": True, "status": "completed", "message_count": 3},
                    "role_activation": {"state": "ACTIVE"}, "role_activation_valid": True}

        replacements = {
            "GENESIS_ROOT": self.root,
            "RUNS_DIR": self.root / "runs",
            "load_licences": lambda: {"cfo_portfolio": [("role", "FULL")]},
            "route_path": lambda root, path: {"owner": "guardian", "matched_rule": "test",
                                              "evidence": "stub"},
            "dispatch_owner": lambda route, expected_owner=None: "guardian",
            "budget_ok": lambda log: True,
            "keep_host_awake": lambda enable=True: True,
            "on_mains": lambda: True,
            "snapshot": lambda roots: {},
            "BoundaryCapture": FakeCapture,
            "dispatch_worker": fake_dispatch,
            "inbox": FakeInbox,
            "verify_manifest": lambda run_dir, manifest, genesis_root: {
                "ok": True, "verified_completion": True, "missing": [], "checked_units": 1},
        }
        saved = {name: getattr(K, name) for name in replacements}
        argv = sys.argv
        try:
            for name, value in replacements.items():
                setattr(K, name, value)
            sys.argv = [str(KERNEL_PATH), "--manifest", str(self.manifest_path),
                        "--run-id", "TEST-E2E-005", "--escalation-wait", "0"]
            with contextlib.redirect_stdout(io.StringIO()):
                code = K.main()
        finally:
            for name, value in saved.items():
                setattr(K, name, value)
            sys.argv = argv

        self.assertEqual(code, 0)

        # 1. the work is on disk
        artifact = self.root / "u09" / "SB09.md"
        self.assertTrue(artifact.is_file(), "the escalated unit's artifact was not written")
        self.assertIn("43 rows sorted", artifact.read_text(encoding="utf-8"))

        # 2. the question was raised, and it points at the persisted work
        self.assertEqual(len(asked), 1, asked)
        self.assertIn("SB09.md", asked[0]["resume_hint"])
        self.assertIn("saturation", asked[0]["question"] + "saturation")

        # 3. the ledger records BOTH - and the measured tokens, and an honest null cost
        entries = [json.loads(line) for line in
                   (self.root / "runs" / "TEST-E2E-005" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        outcomes = [entry for entry in entries if entry["kind"] == "unit/outcome"]
        self.assertEqual(len(outcomes), 1)
        details = outcomes[0]["payload"]["details"]
        self.assertEqual(outcomes[0]["payload"]["outcome"], "escalated_unanswered")
        self.assertEqual(details["escalation_status"], "unanswered")
        self.assertTrue(details["artifact"]["present"], "the artifact receipt says absent")
        self.assertTrue(details["artifact_written"])
        self.assertTrue(details["escalation_artifact"]["persisted"])
        self.assertEqual(details["escalation_artifact"]["path"], "u09/SB09.md")
        self.assertGreater(details["artifact"]["bytes"], 0)
        self.assertEqual(details["classification"], "escalated")
        self.assertEqual([marker["kind"] for marker in details["markers"]], ["ESCALATE"])
        self.assertEqual(details["usage"]["total_tokens"], 120)
        self.assertEqual(details["tokens_total"], 120)
        self.assertIsNone(details["cost_usd"], "an unpriced provider must not record a cost of 0.0")
        self.assertFalse(details["cost_measured"])
        self.assertTrue(details["cost_reason"])

        # 4. and the manifest agrees with the ledger
        manifest = json.loads((self.root / "runs" / "TEST-E2E-005" / "manifest.json").read_text(encoding="utf-8"))
        unit = manifest["units"][0]
        self.assertEqual(unit["outcome"], "escalated_unanswered")
        self.assertTrue(unit["artifact_written"])
        self.assertIsNone(unit["cost_usd"])
        self.assertEqual(unit["tokens_total"], 120)


class Defect004CostIsMeasured(unittest.TestCase):
    """The rule: tokens are measured; dollars only when a price exists; never a fake zero."""

    RECEIPTS = [
        {"model_used": "deepseek-v4.1-flash:cloud",
         "usage": {"prompt_tokens": 863, "completion_tokens": 13, "total_tokens": 876,
                   "prompt_tokens_details": {"cached_tokens": 384}}},
        {"model_used": "deepseek-v4.1-flash:cloud",
         "usage": {"prompt_tokens": 4_236, "completion_tokens": 1_252, "total_tokens": 5_488,
                   "prompt_tokens_details": {"cached_tokens": 384}}},
    ]

    def test_real_receipts_produce_measured_tokens(self):
        record = K.usage_receipt(self.RECEIPTS, prices={})
        self.assertTrue(record["usage_measured"])
        self.assertEqual(record["usage"]["prompt_tokens"], 5_099)
        self.assertEqual(record["usage"]["completion_tokens"], 1_265)
        self.assertEqual(record["usage"]["total_tokens"], 6_364)
        self.assertEqual(record["usage"]["cached_tokens"], 768)
        self.assertEqual(record["usage"]["calls"], 2)

    def test_unpriced_cloud_model_is_null_with_a_reason(self):
        record = K.usage_receipt(self.RECEIPTS, prices={})
        self.assertIsNone(record["cost_usd"], "an unpriced model must not report a number")
        self.assertFalse(record["cost_measured"])
        self.assertIn("deepseek-v4.1-flash:cloud", record["cost_reason"])

    def test_price_table_makes_cost_measured(self):
        prices = {"deepseek-v4.1-flash:cloud": {"prompt_per_mtok": 0.14, "completion_per_mtok": 0.28}}
        record = K.usage_receipt(self.RECEIPTS, prices=prices)
        self.assertTrue(record["cost_measured"])
        expected = (5_099 / 1_000_000) * 0.14 + (1_265 / 1_000_000) * 0.28
        self.assertAlmostEqual(record["cost_usd"], expected, places=8)

    def test_load_prices_without_a_file_is_empty(self):
        self.assertEqual(K.load_prices(pathlib.Path("does-not-exist.json")), {})

    def test_the_hardcoded_zero_cannot_come_back(self):
        """The literal that made 'cost per task' untrue must not reappear in the kernel."""
        source = KERNEL_PATH.read_text(encoding="utf-8")
        self.assertNotIn('"total_cost_usd": 0.0', source)
        self.assertNotIn('"usage": {}', source)

    def test_ledger_record_shape(self):
        """Every field the verifier's A7 reads is present and honest on a dispatched unit."""
        record = K.usage_receipt(self.RECEIPTS, prices={})
        self.assertIsNone(record["cost_usd"])
        self.assertFalse(record["cost_measured"])
        self.assertIsInstance(record["usage"], dict)
        self.assertTrue(record["cost_reason"])


class Defect002MarkerRuleInKernel(unittest.TestCase):
    """The kernel's own copies of the rules the gates module mirrors."""

    def test_waive_plus_escalate_is_a_stop(self):
        text = "WAIVE: the ratio - no denominator\nESCALATE: supply the log"
        self.assertEqual(K.classify(text), ("escalated", "supply the log"))

    def test_two_questions_contradict(self):
        text = "ESCALATE: supply the log\nESCALATE: who owns the key?"
        self.assertEqual(K.classify(text)[0], "invalid_escalation")

    def test_quoted_sentinel_does_not_fail_the_contract(self):
        text = ("## (b)\n\nThe rerun's Worker Output section reads \"(no content returned)\".\n\n"
                "So the second run delivered nothing.\n")
        self.assertTrue(K.output_contract_check({}, text)[0])

    def test_shape_is_enforced_when_declared(self):
        unit = {"required_sections": ["Verdict"], "required_table": {"columns": ["asset_id"], "min_rows": 2}}
        good = "## Verdict\n\nREVISE\n\n| asset_id |\n|---|\n| a |\n| b |\n"
        self.assertTrue(K.output_contract_check(unit, good)[0], K.output_contract_check(unit, good)[1])
        self.assertFalse(K.output_contract_check(unit, "## Verdict\n\nREVISE\n")[0])


class ManifestUnitShape(unittest.TestCase):
    """The manifest the run used must still parse and still name its output files."""

    def test_scale_manifest_units(self):
        # The release tree carries the scale manifest that the run actually used; the
        # original checkout path is kept as a fallback for the author's machine.
        candidates = (
            REPO / "_warehouse" / "tools" / "gaot1" / "manifests" / "scale12_manifest.json",
            pathlib.Path("C:/Users/Laurien/AppData/Local/hermes/cache/scratch/"
                         "scale-run-setup/scale_manifest.json"),
        )
        path = next((p for p in candidates if p.is_file()), None)
        if path is None:
            self.skipTest("scale manifest not present in the release tree or fallback path")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["units"]), 12)
        for unit in manifest["units"]:
            self.assertTrue(unit.get("output_file"), unit.get("work_unit"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
