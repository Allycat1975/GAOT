"""Pins the paper's semantics: chosen-option confidence, modes, the gate deny-list, shadow corpus.

These tests exist to stop the four corrections from drifting back:

1. `c(s)` is a probability of the chosen option; a margin never gates.
2. SHADOW records both choices without changing behaviour.
3. CASCADE and GUARD exist, and GUARD is the only safe mode for an irreversible decision.
4. The nine gates raise instead of returning a decision.

Run: python -m unittest _warehouse/tools/jev/tests/test_delegation.py -v
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[4]))

from _warehouse.tools.jev import delegation  # noqa: E402
from _warehouse.tools.jev.evidence import (  # noqa: E402
    CLASSIFIER_VERSION,
    select_evidence,
)
from _warehouse.tools.jev.delegation import (  # noqa: E402
    ChosenConfidence,
    GateDecisionRefused,
    Mode,
    ModeNotPermitted,
    ShadowLog,
    ThresholdNotFittable,
    assert_delegable,
    assert_mode_permitted,
    cascade,
    guard,
    probabilistic_confidence,
    rule_scorer_confidence,
    tau_star,
)


class GateDenyListTest(unittest.TestCase):
    """The nine gate decisions must raise, not answer. This is the paper's failure mode as code."""

    GATES = {
        "gaot.licence_admission": "licence",
        "licence.admit_role": "licence",
        "gaot.write_boundary": "write_boundary",
        "boundary.path_select": "write_boundary",
        "gaot.owner_route": "owner_authority_routing",
        "completion.acceptance": "completion_acceptance",
        "escalate_vs_answer": "escalate_vs_answer",
        "budget.clock_check": "budget_clock",
        "resume.eligibility": "resume_eligibility",
        "jev.eligibility": "jev_eligibility",
        "classifier.self_promotion": "classifier_self_promotion",
    }

    def test_all_nine_gates_raise(self):
        seen = set()
        for decision_point, expected in self.GATES.items():
            with self.assertRaises(GateDecisionRefused, msg=decision_point) as ctx:
                assert_delegable(decision_point)
            self.assertEqual(ctx.exception.gate, expected, decision_point)
            self.assertIn(ctx.exception.gate, delegation.GATE_IDS)
            seen.add(ctx.exception.gate)
        self.assertEqual(seen, set(delegation.GATE_IDS), "every gate must be covered")

    def test_cascade_and_guard_raise_on_a_gate(self):
        confidence = probabilistic_confidence(0.999, choice="yes")
        tau = delegation.Threshold(value=0.5, q_L=0.6, delta_c=1.0, v=10.0,
                                   n_calibration=100, method="test")
        for call in (lambda: cascade("gaot.licence_admission", confidence, "no", tau),
                     lambda: guard("completion.acceptance", "accept")):
            with self.assertRaises(GateDecisionRefused):
                call()

    def test_a_choice_is_not_mistaken_for_a_gate(self):
        for decision_point in ("evidence.select", "role.select", "engine.select",
                               "skill.select", "model.select"):
            self.assertIsNone(delegation.gate_of(decision_point), decision_point)


class ConfidenceSemanticsTest(unittest.TestCase):
    """A margin is not a probability and must never be the gating quantity."""

    def test_rule_scorer_reports_no_probability(self):
        confidence = rule_scorer_confidence(top_two_margin=0.42,
                                           margin_kind="top_two_score_margin")
        self.assertIsNone(confidence.probability)
        self.assertFalse(confidence.delegable)
        self.assertIn("threshold rule", confidence.blocked_by)
        doc = confidence.to_dict()
        self.assertEqual(doc["probability_kind"],
                         "rule_based_scorer_no_calibrated_probability")
        self.assertIn("diagnostic_only_not_a_probability", doc["top_two_margin_kind"])

    def test_a_huge_margin_cannot_delegate(self):
        """The regression this whole module exists for: 0.99 margin, still no delegation."""
        confidence = rule_scorer_confidence(top_two_margin=0.99,
                                           margin_kind="top_two_score_margin", choice="a")
        tau = delegation.Threshold(value=0.01, q_L=0.5, delta_c=1.0, v=1.0,
                                   n_calibration=100, method="test")
        outcome = cascade("evidence.select", confidence, "planner-choice", tau)
        self.assertFalse(outcome.delegated)
        self.assertEqual(outcome.chosen, "planner-choice")
        self.assertIn("c(s) is not a probability", outcome.reason)

    def test_probability_is_validated(self):
        self.assertEqual(probabilistic_confidence(0.98).probability, 0.98)
        with self.assertRaises(ValueError):
            probabilistic_confidence(1.4)

    def test_selection_confidence_is_none_and_margin_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            boundary = root / "b"
            boundary.mkdir()
            (boundary / "a.md").write_text("alpha beta gamma " * 200, encoding="utf-8")
            (boundary / "b.md").write_text("alpha beta delta", encoding="utf-8")
            unit = {"work_unit": "U1", "boundary": "b",
                    "task": "write about alpha beta gamma", "definition_of_done": ["alpha"]}
            selection = select_evidence(unit, root, budget_chars=1200)
            self.assertIsNone(selection.confidence)
            self.assertEqual(selection.confidence_kind,
                             "rule_based_scorer_no_calibrated_probability")
            # A budget this small forces a boundary, so the diagnostic margin exists...
            self.assertGreaterEqual(selection.payload["files_excluded"], 1)
            doc = selection.to_dict()
            self.assertFalse(doc["delegable"])
            self.assertIn("diagnostic_only_not_a_probability", doc["top_two_margin_kind"])


class ThresholdRuleTest(unittest.TestCase):
    def test_closed_form_matches_the_paper(self):
        # tau_d = max(0, q_L - dC/V)
        self.assertAlmostEqual(tau_star(0.9, 0.1, 1.0), 0.8)
        self.assertAlmostEqual(tau_star(0.2, 1.0, 1.0), 0.0)
        # A cheap call tolerates a much less accurate model.
        self.assertAlmostEqual(tau_star(0.8, 0.09, 0.01), 0.0)
        # An expensive mistake demands near-certainty.
        self.assertAlmostEqual(tau_star(0.9, 0.01, 1000.0), 0.89999)

    def test_v_zero_is_refused_not_clamped(self):
        with self.assertRaises(ThresholdNotFittable):
            tau_star(0.9, 0.1, 0.0)

    def test_corpus_refuses_to_fit_without_probabilities(self):
        corpus = delegation.CalibrationCorpus()
        for _ in range(50):
            corpus.add(confidence=None, chosen="a", correct=True)
        self.assertIsNone(corpus.fit(q_L=0.9, delta_c=0.1, v=1.0))
        self.assertIsNone(corpus.fit(q_L=None, delta_c=0.1, v=1.0))


class ModeTest(unittest.TestCase):
    def test_guard_is_required_for_irreversible(self):
        assert_mode_permitted(Mode.GUARD, irreversible=True)
        assert_mode_permitted(Mode.SHADOW, irreversible=True)
        for mode in (Mode.REPLACE, Mode.CASCADE, Mode.ASSIST, Mode.TRIGGER):
            with self.assertRaises(ModeNotPermitted):
                assert_mode_permitted(mode, irreversible=True)
        assert_mode_permitted(Mode.CASCADE, irreversible=False)
        self.assertEqual(delegation.recommended_mode(irreversible=True), Mode.GUARD)
        self.assertEqual(delegation.recommended_mode(irreversible=False), Mode.CASCADE)

    def test_cascade_delegates_only_above_tau(self):
        tau = delegation.Threshold(value=0.95, q_L=0.9, delta_c=0.5, v=10.0,
                                   n_calibration=100, method="test")
        high = cascade("evidence.select", probabilistic_confidence(0.99, choice="jev-pick"),
                       "planner-pick", tau)
        self.assertTrue(high.delegated)
        self.assertEqual(high.chosen, "jev-pick")
        low = cascade("evidence.select", probabilistic_confidence(0.70, choice="jev-pick"),
                      "planner-pick", tau)
        self.assertFalse(low.delegated)
        self.assertEqual(low.chosen, "planner-pick")
        none = cascade("evidence.select", probabilistic_confidence(0.99), "planner-pick", None)
        self.assertFalse(none.delegated)
        self.assertIn("no fitted tau_d", none.reason)

    def test_guard_vetoes_abstains_and_never_false_approves(self):
        veto = guard("evidence.select", ["p"], violation="gated candidate: own_output")
        self.assertEqual(veto.decided_by, "vetoed")
        self.assertIsNone(veto.chosen)
        abstain = guard("evidence.select", ["p"], confidence=rule_scorer_confidence(
            top_two_margin=0.9, margin_kind="top_two_score_margin"))
        self.assertEqual(abstain.decided_by, "planner")
        self.assertIn("ABSTAIN", abstain.reason)
        approve = guard("evidence.select", ["p"],
                        confidence=probabilistic_confidence(0.99),
                        tau=delegation.Threshold(value=0.9, q_L=0.9, delta_c=0.1, v=10.0,
                                                 n_calibration=100, method="test"))
        self.assertEqual(approve.decided_by, "jev")
        self.assertIn("APPROVE", approve.reason)
        send_back = guard("evidence.select", ["p"],
                          confidence=probabilistic_confidence(0.10),
                          tau=delegation.Threshold(value=0.9, q_L=0.9, delta_c=0.1, v=10.0,
                                                   n_calibration=100, method="test"))
        self.assertEqual(send_back.decided_by, "vetoed")


class ShadowCorpusTest(unittest.TestCase):
    def _selection(self, tmp: Path):
        root = tmp
        boundary = root / "b"
        boundary.mkdir()
        (boundary / "keep.md").write_text("alpha beta gamma " * 100, encoding="utf-8")
        (boundary / "noise.md").write_text("unrelated words", encoding="utf-8")
        unit = {"work_unit": "U1", "boundary": "b", "task": "alpha beta gamma ",
                "definition_of_done": ["cite alpha"]}
        return unit, select_evidence(unit, root)

    def test_record_shape_and_jsonl_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            unit, selection = self._selection(Path(tmp))
            record = delegation.ShadowRecord.build(
                run_id="RUN", unit="U1", decision_point="evidence.select",
                state={"task": unit["task"]}, state_basis=["unit.task"],
                question="Which evidence files should this unit's packet contain?",
                options=[{"option_id": "b/keep.md", "score": 0.5}],
                jev_choice=selection.recommended, jev_score=0.5,
                confidence=delegation.rule_scorer_confidence(top_two_margin=0.1,
                                                             margin_kind="test"),
                planner_choice=["b/noise.md"], planner_basis="kernel path order",
                agreement={"exact_set_equal": False, "jaccard": 0.0},
                outcome={"known": True, "valid_artefact": True})
            log = ShadowLog(Path(tmp) / "shadow.jsonl")
            log.append(record)
            log.append(record)
            rows = log.read()
            self.assertEqual(len(rows), 2)
            row = rows[0]
            for key in ("schema_version", "state_digest", "question", "options", "jev",
                        "planner", "agreement", "outcome", "record_digest", "mode"):
                self.assertIn(key, row)
            self.assertIsNone(row["jev"]["probability"])
            self.assertEqual(row["jev"]["top_two_margin_kind"],
                             "diagnostic_only_not_a_probability: test")
            self.assertEqual(row["mode"], Mode.SHADOW)
            self.assertEqual(rows[0]["record_digest"], rows[1]["record_digest"])
            self.assertEqual(json.loads(json.dumps(row))["run_id"], "RUN")


if __name__ == "__main__":
    unittest.main(verbosity=2)
