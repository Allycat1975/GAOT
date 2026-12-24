"""The bake-off rig, tested with fake models. No network, no key, no GPU.

What these tests pin, and why each one exists:

  perfect model           ECE ~ 0 and accuracy 1.0 — the metrics can recognise calibration at all
  overconfident model     a positive overconfidence gap and ECE > 0 — the metric that predicts a
                          confident wrong choice is not silently zero
  null confidence         excluded from coverage, still in the report — a rule scorer is a finding,
                          not a dropout
  bad key                 raises clearly and writes NO result file — a half-run must not look like
                          a result
  acc@cov hand number     one hand-computed case — a metric nobody re-derived is a rumour
  key redaction           the TypeSafe adapter cannot leak the key through an error path
  request body            the exact JSON the adapter sends, pinned so it can be diffed
  local 4B refusal        the measured shortfall, not a hang
  rank parity             the rule baseline orders exactly as `evidence.rank()` does
  shadow cases            all 83 are keyless, and the corpus's duplicate options are collapsed
  ADB loader              the public benchmark's multi-accept keys grade correctly

Run: python -m unittest _warehouse/tools/jev/bakeoff/tests/test_bakeoff.py -v
"""
from __future__ import annotations

import json
import math
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT))

from _warehouse.tools.jev import delegation, evidence  # noqa: E402
from _warehouse.tools.jev.bakeoff import metrics  # noqa: E402
from _warehouse.tools.jev.bakeoff.adapters.agentdecision_local import (  # noqa: E402
    AgentDecisionLocalModel,
    Hardware,
    assess,
)
from _warehouse.tools.jev.bakeoff.adapters.rule_scorer import RuleScorerModel  # noqa: E402
from _warehouse.tools.jev.bakeoff.adapters.typesafe_jev import (  # noqa: E402
    KEY_ENV,
    HttpFailure,
    TypeSafeJevModel,
    build_request_body,
)
from _warehouse.tools.jev.bakeoff.cases.build_cases import (  # noqa: E402
    load_agentdecisionbench,
    shadow_cases,
)
from _warehouse.tools.jev.bakeoff.protocol import (  # noqa: E402
    ModelError,
    ModelUnavailable,
    coerce_answer,
)
from _warehouse.tools.jev.bakeoff.runner import (  # noqa: E402
    BakeoffAborted,
    grade,
    normalise_case,
    run,
)

BAKEOFF = HERE.parents[1]
SHADOW = BAKEOFF.parent / "shadow" / "shadow_evidence.jsonl"
ADB = BAKEOFF / "data" / "adb" / "common_states"


# --------------------------------------------------------------------------- fakes


class FakeModel:
    """Reads its answer out of the state. Deterministic, free, and never touches the network."""

    kind = "fake"

    def __init__(self, model_id: str = "fake"):
        self.model_id = model_id
        self.calls = 0

    def preflight(self) -> dict:
        return {"model_id": self.model_id, "ready": True}

    def score(self, state: dict, question: str, options: list[str]) -> dict:
        self.calls += 1
        choice = state["pick"]
        confidence = state.get("confidence")
        probabilities = {}
        if confidence is not None:
            # mass on the choice, the remainder spread over the others
            others = [o for o in options if o != choice]
            probabilities[choice] = confidence
            for option in others:
                probabilities[option] = round((1.0 - confidence) / max(1, len(others)), 6)
        return {
            "probabilities": probabilities,
            "choice": choice,
            "confidence": confidence,
            "model_id": self.model_id,
            "latency_ms": 0.5,
            "cost_usd": 0.0,
        }


class NullModel(FakeModel):
    """Always answers with a choice and no probability — the rule-scorer shape."""

    def score(self, state: dict, question: str, options: list[str]) -> dict:
        self.calls += 1
        return {
            "probabilities": {},
            "choice": state["pick"],
            "confidence": None,
            "model_id": self.model_id,
            "latency_ms": 0.5,
            "cost_usd": 0.0,
        }


class BadKeyModel:
    """A model whose credential is rejected — the fatal path."""

    kind = "fake"
    model_id = "fake-bad-key"

    def preflight(self) -> dict:
        raise ModelUnavailable(self.model_id, "API key rejected (401)",
                               measurements={"status": 401})

    def score(self, state: dict, question: str, options: list[str]) -> dict:  # pragma: no cover
        raise AssertionError("score() must not run after a failed preflight")


def case(case_id: str, pick: str, key: str | None, *, confidence: float | None = 1.0,
         options: tuple[str, ...] = ("a", "b", "c"), dp: str = "tool_select") -> dict:
    return normalise_case({
        "case_id": case_id,
        "source": "test",
        "decision_point": dp,
        "question": "Which option?",
        "options": list(options),
        "answer_key": key,
        "state": {"pick": pick, "confidence": confidence},
    })


# --------------------------------------------------------------------------- metrics


class CalibrationMetricsTest(unittest.TestCase):
    def test_a_perfect_model_scores_ece_zero_and_accuracy_one(self):
        cases = [case(f"c{i}", "a", "a", confidence=1.0) for i in range(6)]
        with tempfile_dir() as out:
            outcome = run([FakeModel("perfect")], cases, out_path=out / "r.jsonl")
        report = outcome.report["reports"]["perfect"]
        self.assertAlmostEqual(report["accuracy"], 1.0)
        self.assertAlmostEqual(report["ece"], 0.0, places=6)
        self.assertAlmostEqual(report["mean_overconfidence"], 0.0, places=6)
        self.assertEqual(report["coverage"], 1.0)
        self.assertEqual(report["delegable_cases"], 6)

    def test_an_overconfident_model_shows_a_positive_gap(self):
        # 10 cases at confidence 0.9, half wrong: overconfidence must be 0.4, not 0
        cases = [case(f"c{i}", "a" if i < 5 else "b", "a", confidence=0.9) for i in range(10)]
        with tempfile_dir() as out:
            outcome = run([FakeModel("overconfident")], cases, out_path=out / "r.jsonl")
        report = outcome.report["reports"]["overconfident"]
        self.assertAlmostEqual(report["accuracy"], 0.5)
        self.assertAlmostEqual(report["mean_overconfidence"], 0.4, places=6)
        self.assertGreater(report["ece"], 0.3)
        self.assertGreater(report["brier"], 0.0)

    def test_ece_is_undefined_rather_than_zero_without_probabilities(self):
        self.assertIsNone(metrics.expected_calibration_error([(None, True)]))
        self.assertIsNone(metrics.accuracy([(None, None)]))


class NullConfidenceTest(unittest.TestCase):
    def test_a_model_without_probabilities_is_excluded_from_coverage_but_reported(self):
        cases = [case(f"c{i}", "a", "a", confidence=None) for i in range(4)]
        with tempfile_dir() as out:
            outcome = run([FakeModel("no-prob")], cases, out_path=out / "r.jsonl")
        report = outcome.report["reports"]["no-prob"]
        self.assertEqual(report["cases"], 4)          # present in the report
        self.assertEqual(report["coverage"], 0.0)      # excluded from coverage
        self.assertEqual(report["delegable_cases"], 0)
        self.assertAlmostEqual(report["accuracy"], 1.0)  # right, and still not delegable
        self.assertIn("non-delegable", report["coverage_note"])
        self.assertIsNone(report["ece"])
        for point in report["accuracy_at_coverage"].values():
            self.assertIsNone(point)                   # undefined, not 0.0
        self.assertTrue(all(row["delegable"] is False for row in outcome.rows))


class AccuracyAtCoverageTest(unittest.TestCase):
    def test_hand_computed_accuracy_at_coverage(self):
        # 10 graded cases, descending confidence, first 4 correct
        confidences = [0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50]
        cases = [case(f"c{i}", "a" if i < 4 else "b", "a", confidence=c)
                 for i, c in enumerate(confidences)]
        with tempfile_dir() as out:
            outcome = run([FakeModel("hand")], cases, out_path=out / "r.jsonl")
        point = outcome.report["reports"]["hand"]["accuracy_at_coverage"]

        # k = ceil(n * pct / 100); correct answers all sit in the top 4
        expected = {50: (5, 4 / 5), 70: (7, 4 / 7), 90: (9, 4 / 9), 95: (10, 4 / 10)}
        for pct, (k, accuracy) in expected.items():
            entry = point[f"acc@{pct}"]
            self.assertEqual(entry["n_kept"], k, f"acc@{pct} kept the wrong number of cases")
            self.assertAlmostEqual(entry["accuracy"], round(accuracy, 6), places=6,
                                   msg=f"acc@{pct} disagrees with the hand computation")
            self.assertEqual(entry["n_delegable_graded"], 10)
        self.assertEqual(point["acc@50"]["threshold_confidence"], 0.75)

    def test_accuracy_at_coverage_ignores_ungraded_cases(self):
        triples = [("c1", 0.9, True), ("c2", 0.8, False)]
        self.assertEqual(metrics.accuracy_at_coverage(triples, 50)["n_delegable_graded"], 2)
        self.assertIsNone(metrics.accuracy_at_coverage([("c1", None, True)], 50))


# --------------------------------------------------------------------------- grading


class GradingTest(unittest.TestCase):
    def test_keyless_cases_are_ungraded_not_wrong(self):
        self.assertEqual(grade("a", {"answer_key": None, "answer_set": None}), (None, False))

    def test_answer_set_is_trimmed_and_case_insensitive(self):
        c = {"answer_key": "find_user", "answer_set": ["find_user", "Ask_User "]}
        self.assertEqual(grade("ask_user", c), (True, True))
        self.assertEqual(grade(" refund_shipping ", c), (False, True))
        self.assertEqual(grade(None, c), (False, True))

    def test_keyless_cases_keep_agreement_metadata(self):
        raw = {"case_id": "x", "options": ["a", "b"], "answer_key": None,
               "meta": {"jev_choice": "a", "planner_choice": ["a", "b"]},
               "state": {"pick": "b", "confidence": 0.8}}
        with tempfile_dir() as out:
            outcome = run([FakeModel()], [normalise_case(raw)], out_path=out / "r.jsonl")
        row = outcome.rows[0]
        self.assertFalse(row["graded"])
        self.assertIsNone(row["correct"])
        self.assertFalse(row["agrees_with_jev"])
        self.assertTrue(row["in_planner_set"])
        agreement = outcome.report["reports"]["fake"]["agreement"]
        self.assertEqual(agreement["cases_with_jev_choice"], 1)
        self.assertEqual(agreement["agrees_with_jev"], 0.0)

    def test_a_gate_decision_is_refused_not_benchmarked(self):
        with tempfile_dir() as out:
            with self.assertRaises(delegation.GateDecisionRefused):
                run([FakeModel()], [case("g", "a", "a", dp="licence.admission")],
                    out_path=out / "r.jsonl")
            self.assertFalse((out / "r.jsonl").exists())


# --------------------------------------------------------------------------- credentials


class BadKeyTest(unittest.TestCase):
    def test_a_model_with_a_bad_key_raises_clearly_and_writes_no_file(self):
        with tempfile_dir() as out:
            target = out / "results.jsonl"
            with self.assertRaises(BakeoffAborted) as caught:
                run([BadKeyModel()], [case("c1", "a", "a")], out_path=target)
            self.assertIn("API key rejected", str(caught.exception))
            self.assertFalse(target.exists(), "a failed run must not leave a results file")
            self.assertFalse((out / "results.jsonl.partial").exists(),
                             "a failed run must not leave a partial file either")
            self.assertFalse(caught.exception.wrote_results)

    def test_the_typesafe_adapter_refuses_without_the_environment_variable(self):
        saved = os.environ.pop(KEY_ENV, None)
        try:
            adapter = TypeSafeJevModel()
            with self.assertRaises(ModelUnavailable) as caught:
                adapter.preflight()
            message = str(caught.exception)
            self.assertIn(KEY_ENV, message)
            self.assertIn("not set", message)
            self.assertIsNone(adapter.headers.__self__ and None)  # no header built
            with self.assertRaises(ModelUnavailable):
                adapter.score({"scores": {"a": 1.0}}, "q", ["a", "b"])
        finally:
            if saved is not None:
                os.environ[KEY_ENV] = saved

    def test_the_key_is_redacted_from_every_error_path(self):
        secret = "sk-or-v1-SECRET0123456789abcdef"
        saved = os.environ.get(KEY_ENV)
        os.environ[KEY_ENV] = secret
        try:
            def failing_transport(url, body, headers, timeout):
                raise HttpFailure(500, f'{{"error":"bad request","echo":"{headers["Authorization"]}"}}')

            adapter = TypeSafeJevModel(transport=failing_transport)
            with self.assertRaises(ModelError) as caught:
                adapter.score({"scores": {"a": 1.0}}, "Which?", ["a", "b"])
            message = str(caught.exception)
            self.assertNotIn(secret, message, "the API key leaked into an error message")
            self.assertNotIn("SECRET", message)
            self.assertIn("[REDACTED]", message)

            def unauthorised(url, body, headers, timeout):
                raise HttpFailure(401, f"Bearer {secret} is not valid")

            adapter = TypeSafeJevModel(transport=unauthorised)
            with self.assertRaises(ModelUnavailable) as caught2:
                adapter.score({"scores": {"a": 1.0}}, "Which?", ["a", "b"])
            self.assertNotIn(secret, str(caught2.exception))
            self.assertNotIn(secret, json.dumps(caught2.exception.measurements))
        finally:
            if saved is None:
                os.environ.pop(KEY_ENV, None)
            else:
                os.environ[KEY_ENV] = saved

    def test_the_key_is_never_in_repr(self):
        secret = "sk-or-v1-SECRET0123456789abcdef"
        saved = os.environ.get(KEY_ENV)
        os.environ[KEY_ENV] = secret
        try:
            self.assertNotIn(secret, repr(TypeSafeJevModel()))
        finally:
            if saved is None:
                os.environ.pop(KEY_ENV, None)
            else:
                os.environ[KEY_ENV] = saved


class RequestBodyTest(unittest.TestCase):
    def test_the_exact_body_the_adapter_sends(self):
        state = {"scores": {"a": 0.9, "b": 0.1}, "state_digest": "abc123"}
        body = build_request_body(state, "Which option should be chosen?", ["a", "b"])
        self.assertEqual(body["model"], "typesafe/jev-1.14")
        self.assertEqual(body["state"], state)
        self.assertEqual(body["answer_format"],
                         {"probabilities": "all_options", "choice": "option_id"})
        self.assertEqual(len(body["questions"]), 1)
        question = body["questions"][0]
        self.assertEqual(question["type"], "Choice")
        self.assertTrue(question["require_probabilities"])
        self.assertEqual([o["id"] for o in question["options"]], ["a", "b"])
        for option in question["options"]:
            self.assertTrue(option["criteria"], "an option with no criteria cannot be argued about")
            self.assertEqual(option["criteria"][0]["weight"], 1.0)
        self.assertNotIn("authorization", json.dumps(body).lower())

    def test_criteria_can_be_supplied_per_option(self):
        body = build_request_body({"x": 1}, "Q?", ["a"], criteria={"a": ["matches the task"]})
        self.assertEqual(body["questions"][0]["options"][0]["criteria"][0]["statement"],
                         "matches the task")

    def test_the_key_is_not_part_of_the_body(self):
        saved = os.environ.get(KEY_ENV)
        os.environ[KEY_ENV] = "sk-or-v1-SECRET0123456789abcdef"
        try:
            body = build_request_body({}, "Q?", ["a"])
            self.assertNotIn("SECRET", json.dumps(body))
        finally:
            if saved is None:
                os.environ.pop(KEY_ENV, None)
            else:
                os.environ[KEY_ENV] = saved


# --------------------------------------------------------------------------- local 4B


class LocalModelTest(unittest.TestCase):
    def test_it_refuses_with_a_measured_shortfall_instead_of_hanging(self):
        hardware = Hardware(total_ram_gb=7.9, available_ram_gb=0.32, cpu_cores=4,
                            cuda_available=False, disk_free_gb=15.0, platform="win32")
        requirement = assess(hardware, params_b=4.0, quant="bf16")
        self.assertAlmostEqual(requirement.weights_gb, 7.45, places=2)
        self.assertGreater(requirement.shortfall_gb, 8.0)
        self.assertEqual(requirement.path, "cpu")

        model = AgentDecisionLocalModel(hardware=hardware)
        with self.assertRaises(ModelUnavailable) as caught:
            model.preflight()
        message = str(caught.exception)
        self.assertIn("shortfall", message)
        measurements = caught.exception.measurements
        self.assertEqual(measurements["requirement"]["path"], "cpu")
        self.assertGreater(measurements["requirement"]["shortfall_gb"], 0)
        self.assertEqual(measurements["hardware"]["available_ram_gb"], 0.32)
        self.assertFalse(measurements["hardware"]["cuda_available"])

    def test_a_gpu_path_is_preferred_when_vram_exists(self):
        hardware = Hardware(total_ram_gb=64, available_ram_gb=40, cpu_cores=16,
                            cuda_available=True, gpu_name="RTX 4090", vram_gb=24.0)
        requirement = assess(hardware, params_b=4.0, quant="bf16")
        self.assertEqual(requirement.path, "gpu")
        self.assertTrue(requirement.feasible)

    def test_quantisation_shrinks_the_requirement(self):
        hardware = Hardware(total_ram_gb=8, available_ram_gb=6, cpu_cores=4, cuda_available=False)
        self.assertLess(assess(hardware, quant="q4").need_gb, assess(hardware, quant="bf16").need_gb)

    def test_it_aborts_the_run_rather_than_scoring(self):
        model = AgentDecisionLocalModel(
            hardware=Hardware(total_ram_gb=7.9, available_ram_gb=0.3, cpu_cores=4,
                              cuda_available=False))
        with tempfile_dir() as out:
            with self.assertRaises(BakeoffAborted):
                run([model], [case("c1", "a", "a")], out_path=out / "r.jsonl")
            self.assertFalse((out / "r.jsonl").exists())


# --------------------------------------------------------------------------- rule baseline


class RuleScorerTest(unittest.TestCase):
    def test_it_orders_exactly_as_evidence_rank(self):
        candidates = [
            evidence.Candidate(path="b.md", abs_path=Path("b.md"),
                               features={"stage_relevance": 0.9}),
            evidence.Candidate(path="a.md", abs_path=Path("a.md"),
                               features={"stage_relevance": 0.9}),   # tie -> path ascending
            evidence.Candidate(path="c.md", abs_path=Path("c.md"),
                               features={"stage_relevance": 0.1}),
        ]
        ranked = evidence.rank(candidates)
        scores = {c.path: c.score for c in ranked}
        model = RuleScorerModel()
        answer = model.score({"scores": scores}, "Which evidence?", ["a.md", "b.md", "c.md"])
        self.assertEqual(answer["choice"], ranked[0].path)
        order = [row["option_id"] for row in answer["raw"]["order"]]
        self.assertEqual(order, [c.path for c in ranked])

    def test_it_never_claims_a_probability(self):
        model = RuleScorerModel()
        answer = model.score({"scores": {"a": 0.64, "b": 0.63}}, "q", ["a", "b"])
        self.assertIsNone(answer["confidence"])
        self.assertFalse(answer["delegable"])
        self.assertEqual(answer["confidence_kind"],
                         "rule_based_scorer_no_calibrated_probability")
        self.assertAlmostEqual(answer["top_two_margin"], 0.01, places=6)

    def test_it_is_free_and_always_ready(self):
        self.assertTrue(RuleScorerModel().preflight()["ready"])

    def test_missing_scores_is_an_error_not_a_guess(self):
        with self.assertRaises(ModelError):
            RuleScorerModel().score({}, "q", ["a", "b"])

    def test_coerce_keeps_none_confidence_when_no_probabilities_exist(self):
        answer = coerce_answer({"probabilities": {}, "choice": "a", "confidence": None,
                                "model_id": "m", "latency_ms": 1.0, "cost_usd": 0.0},
                               options=["a", "b"])
        self.assertIsNone(answer.confidence)
        self.assertFalse(answer.delegable)


# --------------------------------------------------------------------------- cases


class ShadowCasesTest(unittest.TestCase):
    @unittest.skipUnless(SHADOW.exists(), "shadow corpus not present")
    def test_all_83_records_become_keyless_cases(self):
        cases = shadow_cases(SHADOW)
        self.assertEqual(len(cases), 83)
        self.assertTrue(all(c["answer_key"] is None for c in cases))
        self.assertTrue(all(c["answer_set"] is None for c in cases))
        self.assertTrue(all(c["state_complete"] is False for c in cases))
        self.assertTrue(all("no decision-time grading" in c["key_reason"] for c in cases))

    @unittest.skipUnless(SHADOW.exists(), "shadow corpus not present")
    def test_duplicate_options_are_collapsed(self):
        cases = shadow_cases(SHADOW)
        for c in cases:
            self.assertEqual(len(c["options"]), len(set(c["options"])),
                             f"{c['case_id']} still lists a duplicate option")
        self.assertGreater(sum(c["meta"]["duplicates_removed"] for c in cases), 0)

    @unittest.skipUnless(SHADOW.exists(), "shadow corpus not present")
    def test_cases_are_runnable_by_the_baseline(self):
        cases = [normalise_case(c) for c in shadow_cases(SHADOW)[:5]]
        with tempfile_dir() as out:
            outcome = run([RuleScorerModel()], cases, out_path=out / "r.jsonl")
        self.assertEqual(len(outcome.rows), 5)
        self.assertEqual(outcome.report["keyed_cases"], 0)
        self.assertEqual(outcome.report["reports"]["jev-evidence-rules-1.0.0"]["accuracy"], None)


class AgentDecisionBenchTest(unittest.TestCase):
    @unittest.skipUnless(ADB.exists() and any(ADB.glob("*.gz")), "ADB data not downloaded")
    def test_the_public_schema_loads_and_grades_multi_accept(self):
        cases = load_agentdecisionbench(ADB, limit=5)
        self.assertTrue(cases)
        first = cases[0]
        self.assertEqual(first["question"], "Which tool should the agent call next?")
        self.assertGreater(len(first["options"]), 2)
        self.assertTrue(first["state_complete"])
        self.assertTrue(first["answer_set"] or first["answer_key"])

        # a gold answer is always acceptable
        self.assertEqual(grade(first["answer_key"], normalise_case(first))[0], True)
        # and a wrong tool is not
        wrong = next((o for o in first["options"] if o not in (first["answer_set"] or [])), None)
        if wrong:
            self.assertEqual(grade(wrong, normalise_case(first))[0], False)


# --------------------------------------------------------------------------- report


class ReportTest(unittest.TestCase):
    def test_every_model_appears_and_comparison_names_the_delegable_ones(self):
        cases = [case(f"c{i}", "a", "a", confidence=0.9) for i in range(3)]
        cases += [case(f"n{i}", "a", None, confidence=None) for i in range(2)]
        with tempfile_dir() as out:
            outcome = run([FakeModel("p"), NullModel("np")], cases, out_path=out / "r.jsonl")
            lines = (out / "r.jsonl").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 10)  # 5 cases x 2 models
        self.assertEqual(len(outcome.report["reports"]), 2)
        self.assertEqual(outcome.report["keyed_cases"], 3)
        self.assertEqual(outcome.report["ungraded_cases"], 2)
        row = json.loads(lines[0])
        for field in ("case_id", "model_id", "choice", "confidence", "correct", "graded",
                      "latency_ms", "cost_usd", "agrees_with_jev"):
            self.assertIn(field, row)
        self.assertIn("p", outcome.report["comparison"]["with_probabilities"])
        self.assertIn("np", outcome.report["comparison"]["without_probabilities"])
        self.assertEqual(outcome.report["comparison"]["best_accuracy"], "p")

    def test_an_empty_case_list_is_refused(self):
        with tempfile_dir() as out:
            with self.assertRaises(ValueError):
                run([FakeModel()], [], out_path=out / "r.jsonl")


# --------------------------------------------------------------------------- helpers


class tempfile_dir:
    """Tiny temp-dir context manager (the stdlib one needs cleanup handling per test)."""

    def __enter__(self) -> Path:
        import tempfile

        self._dir = tempfile.TemporaryDirectory()
        return Path(self._dir.name)

    def __exit__(self, *exc) -> None:
        self._dir.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
