"""Red tests for disagreement handling (spec §6, §8.5).

Two terminal verdicts on the same run escalate to the Guardian. They are never
averaged and never decided by majority: averaging is how a real finding gets
laundered into a comfortable middle.

Run: C:/Python313/python.exe -m unittest factory/oracle/tests/test_escalation.py -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import escalation  # noqa: E402

RUN = "GAOT-PRD-EXEC-20260909-R2"


def verdict(oracle, term, run_id=RUN, provider="anthropic"):
    return {
        "oracle": oracle,
        "mandate_version": "1.0.0",
        "prompt_sha256": "a" * 64,
        "model": {"provider": provider, "model_id": "%s-large" % provider},
        "run_id": run_id,
        "verdict": term,
        "claims": [],
        "findings": [],
        "falsification_attempts": [],
        "confidence": None,
        "identity": {"signed_by": "canister:chain-key-v1",
                     "signature": "sig:9f2c41d7e0"},
    }


class Unanimous(unittest.TestCase):
    def test_unanimous_terminal_verdict_does_not_escalate(self):
        result = escalation.classify_disagreement([
            verdict("authenticity", "pass"),
            verdict("correctness", "pass", provider="openai"),
        ])
        self.assertEqual(set(result), {"escalate", "reason", "parties"})
        self.assertFalse(result["escalate"])
        self.assertEqual(result["parties"], [])
        self.assertIn("unanimous", result["reason"].lower())


class Disagreement(unittest.TestCase):
    def test_pass_vs_fail_escalates_with_named_parties(self):
        verdicts = [
            verdict("authenticity", "pass"),
            verdict("adversarial", "fail", provider="openai"),
        ]
        result = escalation.classify_disagreement(verdicts)
        self.assertTrue(result["escalate"])
        self.assertEqual(
            [(p["oracle"], p["verdict"]) for p in result["parties"]],
            [("authenticity", "pass"), ("adversarial", "fail")],
        )
        self.assertIn("authenticity", result["reason"])
        self.assertIn("adversarial", result["reason"])

    def test_unsupported_vs_pass_escalates(self):
        result = escalation.classify_disagreement([
            verdict("authenticity", "pass"),
            verdict("completeness", "unsupported", provider="openai"),
        ])
        self.assertTrue(result["escalate"])
        self.assertEqual(
            {p["verdict"] for p in result["parties"]}, {"pass", "unsupported"}
        )

    def test_one_fail_among_three_passes_escalates_not_majority(self):
        result = escalation.classify_disagreement([
            verdict("authenticity", "pass"),
            verdict("correctness", "pass", provider="openai"),
            verdict("completeness", "pass", provider="google"),
            verdict("adversarial", "fail", provider="xai"),
        ])
        self.assertTrue(result["escalate"])
        self.assertEqual(len(result["parties"]), 4)
        for banned in ("average", "consensus", "score", "majority_verdict",
                       "weighted"):
            self.assertNotIn(banned, result)

    def test_every_party_is_traceable_to_an_input_verdict(self):
        verdicts = [
            verdict("authenticity", "pass"),
            verdict("correctness", "inconclusive", provider="openai"),
            verdict("adversarial", "unsupported", provider="google"),
        ]
        result = escalation.classify_disagreement(verdicts)
        source = {(v["oracle"], v["verdict"], v["run_id"]) for v in verdicts}
        for party in result["parties"]:
            self.assertEqual(set(party), set(escalation.PARTY_KEYS))
            self.assertIn((party["oracle"], party["verdict"], party["run_id"]),
                          source)

    def test_inconclusive_alone_does_not_escalate(self):
        result = escalation.classify_disagreement([
            verdict("authenticity", "inconclusive"),
            verdict("adversarial", "inconclusive", provider="openai"),
        ])
        self.assertFalse(result["escalate"])
        self.assertIn("inconclusive", result["reason"])

    def test_pass_plus_inconclusive_is_not_reported_as_unanimous(self):
        result = escalation.classify_disagreement([
            verdict("authenticity", "pass"),
            verdict("adversarial", "inconclusive", provider="openai"),
        ])
        self.assertFalse(result["escalate"])
        self.assertIn("inconclusive", result["reason"])
        self.assertNotIn("unanimous", result["reason"].lower())

    def test_cross_run_verdicts_are_rejected(self):
        with self.assertRaises(ValueError):
            escalation.classify_disagreement([
                verdict("authenticity", "pass"),
                verdict("adversarial", "pass", run_id="GAOT-PRD-EXEC-20260909-R3"),
            ])

    def test_unknown_verdict_is_rejected(self):
        with self.assertRaises(ValueError):
            escalation.classify_disagreement([
                verdict("authenticity", "pass"),
                verdict("adversarial", "mostly-pass", provider="openai"),
            ])

    def test_non_mapping_verdict_is_rejected(self):
        with self.assertRaises(ValueError):
            escalation.classify_disagreement([verdict("authenticity", "pass"), "pass"])

    def test_empty_input_is_not_an_escalation(self):
        result = escalation.classify_disagreement([])
        self.assertFalse(result["escalate"])
        self.assertEqual(result["parties"], [])


if __name__ == "__main__":
    unittest.main()
