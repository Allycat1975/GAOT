"""Spec O-08 / O-07, the waiver half: `pre_anchor` was one boolean with no record.

`context["pre_anchor"] is True` permanently waived two hard gates — the anchored
identity gate (O-08) and the producer-undeclared gate (O-07) — for the whole
panel, with no approver, no expiry, no target and nothing durable written down.
An operator set it once and the corpus was pre-anchor forever.

A waiver is now a grant: scoped to one run id, signed by a named approver, with
an expiry, per-oracle granularity, recorded in the bundle, and it can never waive
judge ≠ producer — that one is the Guardian's hard block, not a policy knob.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import contract, panel  # noqa: E402
from factory.oracle.tests import support  # noqa: E402

NOW = "2026-10-27T12:00:00+00:00"
LATER = "2027-10-27T12:00:00+00:00"


def digest_only(name="adversarial", provider="openai"):
    v = support.verdict(oracle=name, provider=provider)
    v["identity"] = {"signed_by": "unanchored:no-chain-key",
                     "signature": "digest-sha256:" + contract.body_digest(v),
                     "anchored": False,
                     "mode": "digest-only"}
    return v


def grant(**overrides):
    value = {
        "target": support.RUN_ID,
        "approver": "guardian:laurien",
        "expires": LATER,
        "waivers": ["identity"],
        "oracles": ["*"],
        "reason": "the 2026-10-27 corpus predates the anchor authority",
    }
    value.update(overrides)
    return value


def oracles_with_one_unanchored():
    return [
        support.StubOracle("authenticity", "anthropic"),
        support.StubOracle("adversarial", "openai", digest_only()),
    ]


class AWaiverMustBeAGrant(unittest.TestCase):
    def test_a_bare_pre_anchor_boolean_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PreAnchorError) as caught:
                panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                support.ctx(pre_anchor=True, now=NOW))
        message = str(caught.exception)
        self.assertIn("approver", message)
        self.assertIn("expir", message)

    def test_a_grant_without_an_approver_is_refused(self):
        for approver in ("", None, "todo", "tbd"):
            with self.subTest(approver=approver):
                with tempfile.TemporaryDirectory() as run_dir:
                    with self.assertRaises(panel.PreAnchorError):
                        panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                        support.ctx(pre_anchor=grant(approver=approver), now=NOW))

    def test_a_grant_without_an_expiry_is_refused(self):
        for expires in ("", None, "never", "2099-13-45"):
            with self.subTest(expires=expires):
                with tempfile.TemporaryDirectory() as run_dir:
                    with self.assertRaises(panel.PreAnchorError):
                        panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                        support.ctx(pre_anchor=grant(expires=expires), now=NOW))

    def test_an_expired_grant_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PreAnchorError) as caught:
                panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                support.ctx(pre_anchor=grant(expires="2026-10-26T00:00:00+00:00"),
                                            now=NOW))
        self.assertIn("expired", str(caught.exception))

    def test_a_grant_scoped_to_another_run_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PreAnchorError) as caught:
                panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                support.ctx(pre_anchor=grant(target="GAOT-OTHER-RUN"), now=NOW))
        self.assertIn("GAOT-OTHER-RUN", str(caught.exception))
        self.assertIn("target", str(caught.exception))

    def test_a_grant_that_names_no_target_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PreAnchorError):
                panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                support.ctx(pre_anchor=grant(target=""), now=NOW))

    def test_a_grant_cannot_waive_judge_producer(self):
        for waiver in ("judge-producer", "producer-independence", "judge!=producer"):
            with self.subTest(waiver=waiver):
                with tempfile.TemporaryDirectory() as run_dir:
                    with self.assertRaises(panel.PreAnchorError) as caught:
                        panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                        support.ctx(pre_anchor=grant(waivers=[waiver]), now=NOW))
                self.assertIn("hard block", str(caught.exception))

    def test_A_grant_that_covers_both_gates_is_recorded_by_name_and_scope(self):
        result = panel.run_panel(
            [support.StubOracle("authenticity", "anthropic"),
             support.StubOracle("adversarial", "openai", digest_only())],
            tempfile.mkdtemp(),
            {"pre_anchor": grant(waivers=["identity", "producer-undeclared"]), "now": NOW},
        )
        self.assertTrue(result.pre_anchor)
        self.assertEqual(result.pre_anchor_grant["target"], support.RUN_ID)
        self.assertEqual(result.pre_anchor_grant["approver"], "guardian:laurien")
        self.assertEqual(result.pre_anchor_grant["expires"], LATER)
        identity = [e for e in result.exemptions if e["exemption"] == "pre-anchor"]
        self.assertEqual(len(identity), 1, result.exemptions)
        self.assertEqual(identity[0]["approver"], "guardian:laurien")
        self.assertEqual(identity[0]["expires"], LATER)
        self.assertEqual(identity[0]["target"], support.RUN_ID)
        undeclared = [e for e in result.exemptions if e["exemption"] == "producer-undeclared"]
        self.assertEqual(len(undeclared), 1, result.exemptions)

    def test_a_grant_is_per_oracle_when_it_names_oracles(self):
        result = panel.run_panel(
            [support.StubOracle("adversarial", "openai", digest_only()),
             support.StubOracle("correctness", "openai", digest_only("correctness", "openai"))],
            tempfile.mkdtemp(),
            support.ctx(pre_anchor=grant(oracles=["adversarial"]), now=NOW),
        )
        waived = {e["oracle"] for e in result.exemptions if e["exemption"] == "pre-anchor"}
        self.assertEqual(waived, {"adversarial"})
        self.assertEqual(
            [b["oracle"] for b in result.blocking if b["verdict"] == "unanchored-identity"],
            ["correctness"],
        )
        self.assertEqual(result.decision, "block")
        self.assertFalse(result.admitted)

    def test_a_grant_never_waives_the_producer_hard_block(self):
        oracles = [support.StubOracle("authenticity", "anthropic"),
                   support.StubOracle("adversarial", "deepseek")]
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.ProducerIndependenceError):
                panel.run_panel(oracles, run_dir,
                                support.ctx(pre_anchor=grant(waivers=["identity",
                                                                      "producer-undeclared"]),
                                            now=NOW))
        self.assertEqual([o.calls for o in oracles], [0, 0])

    def test_no_grant_means_no_waiver(self):
        with tempfile.TemporaryDirectory() as run_dir:
            result = panel.run_panel(oracles_with_one_unanchored(), run_dir,
                                     support.ctx(now=NOW))
        self.assertFalse(result.pre_anchor)
        self.assertIsNone(result.pre_anchor_grant)
        self.assertEqual(result.decision, "block")
        self.assertTrue(any(b["verdict"] == "unanchored-identity" for b in result.blocking))


if __name__ == "__main__":
    unittest.main()
