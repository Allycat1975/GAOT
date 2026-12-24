"""Tests for the JEV engine. Run: python -m unittest discover -s _warehouse/tools/jev/tests

No pytest in this environment, so plain unittest. Each test builds its own tiny registry: the
point is to test the ENGINE's contract, not the Warehouse's current contents. A test that only
passes against today's candidate file would stop testing anything the day the file changes.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from _warehouse.tools.jev import classify  # noqa: E402
from _warehouse.tools.jev.engine import Registry  # noqa: E402

REQUIRED_FIELDS = {
    "decision_point", "question", "task_digest", "candidates_evaluated", "recommended",
    "alternatives", "confidence", "confidence_kind", "policy_version", "classifier_version",
    "decided_at", "refused", "refusal_reason", "rejected", "weights", "scores",
}


def write_registry(tmp: Path, candidates: list[dict], gates: list[dict],
                   weights: dict | None = None, **extra) -> tuple[Path, Path]:
    candidates_path = tmp / "candidates.json"
    candidates_path.write_text(json.dumps({"version": 1, "pools": {"things": candidates}}),
                               encoding="utf-8")
    spec = {
        "decision_point_id": "test.select",
        "question": "Which thing?",
        "candidate_source": "candidates.json#pools.things",
        "gates": gates,
        "weights": weights or {"capability": 1.0},
        "fallback": {"policy": "refuse"},
    }
    spec.update(extra)
    points_path = tmp / "points.json"
    points_path.write_text(json.dumps({"version": 1, "decision_points": [spec]}), encoding="utf-8")
    return points_path, candidates_path


def cand(cid: str, **kwargs) -> dict:
    base = {"id": cid, "capabilities": [], "health": "healthy", "cost_hint": 0.5,
            "licence_state": "FULL", "availability": True, "authority_required": False}
    base.update(kwargs)
    return base


class GateTests(unittest.TestCase):
    """Every ineligible class is rejected by a gate, and a gated candidate never wins."""

    def _survivors(self, **overrides):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            # The decoy matches the task perfectly and is ineligible in exactly one way.
            decoy = cand("decoy", capabilities=["alpha", "beta", "gamma"], **overrides)
            good = cand("good", capabilities=["alpha"])
            points, pool = write_registry(tmp, [decoy, good], gates=[
                {"gate": "availability"},
                {"gate": "health", "allowed": ["healthy"]},
                {"gate": "licence", "required_state": "FULL"},
                {"gate": "authority"},
            ])
            decision = classify("test.select", "alpha beta gamma", {}, registry=Registry(points, pool))
            return decision

    def test_unavailable_is_gated_out(self):
        d = self._survivors(availability=False)
        self.assertEqual(d.recommended, "good")
        self.assertEqual([r["gate"] for r in d.rejected], ["availability"])
        self.assertIn("unavailable", d.rejected[0]["reason"])

    def test_unhealthy_is_gated_out(self):
        d = self._survivors(health="unhealthy")
        self.assertEqual(d.recommended, "good")
        self.assertEqual(d.rejected[0]["gate"], "health")
        self.assertIn("unhealthy", d.rejected[0]["reason"])

    def test_non_full_licence_is_gated_out(self):
        d = self._survivors(licence_state="CONDITIONAL")
        self.assertEqual(d.recommended, "good")
        self.assertEqual(d.rejected[0]["gate"], "licence")
        self.assertIn("licence_not_full", d.rejected[0]["reason"])

    def test_authority_required_is_gated_out_without_authority(self):
        d = self._survivors(authority_required=True)
        self.assertEqual(d.recommended, "good")
        self.assertEqual(d.rejected[0]["gate"], "authority")

    def test_authority_required_passes_when_authorised(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("needs-authority", capabilities=["alpha"], authority_required=True)],
                gates=[{"gate": "authority"}],
            )
            refused = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            allowed = classify("test.select", "alpha", {"authorised": True},
                               registry=Registry(points, pool))
            self.assertEqual(refused.recommended, None)
            self.assertEqual(allowed.recommended, "needs-authority")

    def test_outside_scope_is_gated_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("scoped", capabilities=["alpha"], metadata={"scopes": ["ip_access"]}),
                 cand("general", capabilities=["alpha"])],
                gates=[{"gate": "scope"}],
            )
            d = classify("test.select", "alpha", {"scope": "temenos"},
                         registry=Registry(points, pool))
            self.assertEqual(d.recommended, "general")
            self.assertEqual(d.rejected[0]["gate"], "scope")
            self.assertIn("outside_scope", d.rejected[0]["reason"])

    def test_context_mismatch_is_gated_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("gaot", capabilities=["alpha"], metadata={"engine": "gaot_harness"}),
                 cand("genie-thing", capabilities=["alpha"], metadata={"engine": "genie"})],
                gates=[{"gate": "context_match", "context_field": "engine",
                        "candidate_field": "engine"}],
            )
            d = classify("test.select", "alpha", {"engine": "genie"}, registry=Registry(points, pool))
            self.assertEqual(d.recommended, "genie-thing")
            self.assertEqual(d.rejected[0]["gate"], "context_match")

    def test_all_gated_out_refuses_and_names_every_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("a", availability=False), cand("b", health="unhealthy")],
                gates=[{"gate": "availability"}, {"gate": "health", "allowed": ["healthy"]}],
            )
            d = classify("test.select", "anything", {}, registry=Registry(points, pool))
            self.assertTrue(d.refused)
            self.assertIsNone(d.recommended)
            self.assertEqual(d.refusal_reason, "no_eligible_candidate")
            self.assertEqual({r["candidate"] for r in d.rejected}, {"a", "b"})


class ScoringTests(unittest.TestCase):
    def test_better_capability_match_ranks_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("weak", capabilities=["alpha"]),
                 cand("strong", capabilities=["alpha", "beta", "gamma"]),
                 cand("nothing", capabilities=["omega"])],
                gates=[{"gate": "availability"}],
            )
            d = classify("test.select", "alpha beta gamma", {}, registry=Registry(points, pool))
            self.assertEqual(d.recommended, "strong")
            self.assertGreater(d.scores["strong"], d.scores["weak"])
            self.assertEqual(d.alternatives[0]["candidate"], "weak")
            self.assertEqual([a["rank"] for a in d.alternatives], [1, 2])

    def test_weights_are_explicit_and_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            weights = {"capability": 0.7, "health": 0.3}
            points, pool = write_registry(tmp, [cand("x", capabilities=["alpha"])],
                                          gates=[], weights=weights)
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertEqual(d.weights, weights)

    def test_weights_not_summing_to_one_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(tmp, [cand("x")], gates=[],
                                          weights={"capability": 0.5})
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertTrue(d.refused)
            self.assertEqual(d.refusal_reason, "invalid_decision_point")

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp, [cand("a", capabilities=["alpha", "beta"]),
                      cand("b", capabilities=["beta"])], gates=[])
            first = classify("test.select", "alpha beta", {}, registry=Registry(points, pool))
            second = classify("test.select", "alpha beta", {}, registry=Registry(points, pool))
            self.assertEqual(first.recommended, second.recommended)
            self.assertEqual(first.scores, second.scores)


class ConfidenceTests(unittest.TestCase):
    def test_clear_winner_has_larger_margin_than_near_tie(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("best", capabilities=["alpha", "beta", "gamma"]),
                 cand("far", capabilities=["delta"])],
                gates=[],
            )
            clear = classify("test.select", "alpha beta gamma", {}, registry=Registry(points, pool))

            points2, pool2 = write_registry(
                tmp,
                [cand("near-a", capabilities=["alpha", "beta"]),
                 cand("near-b", capabilities=["alpha", "gamma"])],
                gates=[],
            )
            tie = classify("test.select", "alpha beta gamma", {}, registry=Registry(points2, pool2))

            self.assertIsNotNone(clear.confidence)
            self.assertIsNotNone(tie.confidence)
            self.assertEqual(clear.confidence_kind, "top_two_score_margin")
            self.assertGreater(clear.confidence, tie.confidence)

    def test_confidence_is_the_margin_not_the_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("a", capabilities=["alpha"]), cand("b", capabilities=["beta"])],
                gates=[],
            )
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertAlmostEqual(d.confidence, d.scores["a"] - d.scores["b"], places=6)

    def test_single_candidate_has_no_margin(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(tmp, [cand("only", capabilities=["alpha"])], gates=[])
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertIsNone(d.confidence)
            self.assertEqual(d.confidence_kind, "single_eligible_candidate")

    def test_low_margin_refuses_only_when_declared(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("a", capabilities=["alpha", "beta"]), cand("b", capabilities=["alpha", "gamma"])],
                gates=[], min_margin=0.5, refuse_on_low_margin=True,
            )
            d = classify("test.select", "alpha beta gamma", {}, registry=Registry(points, pool))
            self.assertTrue(d.refused)
            self.assertEqual(d.refusal_reason, "ambiguous_below_min_margin")

    def test_low_margin_is_advisory_when_not_declared(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("a", capabilities=["alpha", "beta"]), cand("b", capabilities=["alpha", "gamma"])],
                gates=[], min_margin=0.5,
            )
            d = classify("test.select", "alpha beta gamma", {}, registry=Registry(points, pool))
            self.assertFalse(d.refused)
            self.assertTrue(any(note.startswith("low_margin") for note in d.notes))


class RecordShapeTests(unittest.TestCase):
    def test_decision_record_has_every_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp, [cand("a", capabilities=["alpha"]), cand("b", capabilities=["beta"])],
                gates=[])
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            payload = d.to_dict()
            missing = REQUIRED_FIELDS - set(payload)
            self.assertEqual(missing, set(), f"record is missing {sorted(missing)}")
            self.assertEqual(len(payload["task_digest"]), 16)
            self.assertTrue(payload["decided_at"])
            self.assertTrue(payload["policy_version"])
            self.assertTrue(payload["classifier_version"])

    def test_alternatives_present_and_ranked_for_every_non_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(
                tmp,
                [cand("a", capabilities=["alpha"]), cand("b", capabilities=["beta"]),
                 cand("c", capabilities=["gamma"])],
                gates=[],
            )
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertEqual([a["rank"] for a in d.alternatives], [1, 2])
            self.assertNotIn(d.recommended, [a["candidate"] for a in d.alternatives])
            for alt in d.alternatives:
                self.assertIn("score", alt)
                self.assertIn("reason", alt)
            scores = [d.scores[d.recommended]] + [a["score"] for a in d.alternatives]
            self.assertEqual(scores, sorted(scores, reverse=True))

    def test_alternatives_empty_when_refused_for_no_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(tmp, [cand("a", availability=False)],
                                          gates=[{"gate": "availability"}])
            d = classify("test.select", "alpha", {}, registry=Registry(points, pool))
            self.assertEqual(d.alternatives, [])
            self.assertTrue(d.rejected)

    def test_unknown_decision_point_is_named(self):
        d = classify("does.not.exist", "alpha", {})
        self.assertTrue(d.refused)
        self.assertEqual(d.refusal_reason, "unknown_decision_point")
        self.assertIn("does.not.exist", " ".join(d.notes))

    def test_refusal_reason_is_always_a_named_reason(self):
        decisions = [classify("does.not.exist", "alpha", {})]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            points, pool = write_registry(tmp, [cand("a", availability=False)],
                                          gates=[{"gate": "availability"}])
            decisions.append(classify("test.select", "alpha", {}, registry=Registry(points, pool)))
        for decision in decisions:
            with self.subTest(reason=decision.refusal_reason):
                self.assertTrue(decision.refused)
                self.assertTrue(decision.refusal_reason)
                self.assertRegex(decision.refusal_reason, r"^[a-z_]+$")


class WarehouseRegistryTests(unittest.TestCase):
    """The shipped registry must be loadable, and its declared points must actually work."""

    def test_every_declared_decision_point_classifies(self):
        registry = Registry()
        for spec in registry.decision_points():
            with self.subTest(point=spec["decision_point_id"]):
                decision = classify(spec["decision_point_id"], "security review of the docs",
                                    {"engine": "gaot_harness", "authorised": True},
                                    registry=registry)
                self.assertNotIn(decision.refusal_reason, {"unknown_decision_point",
                                                           "candidate_source_unavailable",
                                                           "invalid_decision_point"})

    def test_three_levels_and_two_mirrors_are_registered(self):
        ids = {spec["decision_point_id"] for spec in Registry().decision_points()}
        self.assertTrue({"engine.select", "role.select", "skill.select"} <= ids)
        self.assertTrue({"gaot.licence_admission", "gaot.owner_route"} <= ids)

    def test_owner_route_matches_the_routing_registry(self):
        cases = {"groups/ip_access": "ceo_platform_web3", "_inventory": "ceo_temenos",
                 "outreach": "ceo_platform_web3"}
        for path, expected in cases.items():
            with self.subTest(path=path):
                d = classify("gaot.owner_route", path)
                self.assertEqual(d.recommended, expected)

    def test_unlicensed_role_can_never_be_recommended_for_admission(self):
        # ceo_daily_bread is CONDITIONAL in the live register. Whatever it scores, the gate wins.
        d = classify("gaot.licence_admission", "ceo_daily_bread")
        self.assertNotEqual(d.recommended, "avatar:ceo_daily_bread")
        self.assertNotEqual(d.recommended, "role:ceo_daily_bread")


if __name__ == "__main__":
    unittest.main(verbosity=2)
