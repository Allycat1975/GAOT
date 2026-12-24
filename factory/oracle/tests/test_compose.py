"""Composition: one run, one run id, four oracles, and a genuine pass.

Before this module there was no production composer at all. Every `run_panel`
call site lived in `factory/oracle/tests/`, so nothing outside the tests built a
panel, read `anchors/anchor_receipt.json`, supplied an anchor signer or derived a
run id â€” and composition is where three of the four defeats lived:

* `correctness` took its run id from the *directory name* while the other three
  read the manifest, so a composed panel blocked on its own fixtures
  (`verdicts span multiple run_ids (GAOT-ORACLE-â€¦, genuine_run)`).
* nothing supplied the anchor signer, so every verdict came out `digest-only`
  and the whole panel needed a pre-anchor waiver to be admitted at all.
* the spec's Â§8.2 acceptance case â€” a known-good run passes â€” had never been
  run through a composed panel.

`panel_for_run()` derives the run id once from the manifest, verifies the run's
anchor receipt against the anchor authority, supplies the signer, the provider
lookup, the session store and the repository root, and asserts after the fact
that all four oracles agreed on the run id.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import compose, correctness, panel  # noqa: E402
from factory.oracle.tests import support  # noqa: E402

FIXTURES = support.FIXTURES
GENUINE = FIXTURES / "genuine_run"
FORGED = FIXTURES / "forged_run"
FABRICATED = FIXTURES / "fabricated_run"
GENUINE_RUN_ID = "GAOT-ORACLE-20261027-0002"

JUDGE = compose.Judge(provider="anthropic", model_id="claude-sonnet-4-5",
                      model=support.honest_judge)


class OneRunId(unittest.TestCase):
    def test_the_run_id_is_derived_from_the_manifest(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        self.assertEqual(composed.run_id, GENUINE_RUN_ID)
        self.assertEqual(composed.run_id_evidence["source"], "manifest")
        self.assertEqual(composed.context["run_id"], GENUINE_RUN_ID)

    def test_the_run_id_is_not_the_directory_name(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        self.assertNotEqual(composed.run_id, GENUINE.name)

    def test_all_four_oracles_carry_the_derived_run_id(self):
        result = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE]).run()
        self.assertEqual(result.invalid, [], result.invalid)
        self.assertEqual(
            sorted(v["run_id"] for v in result.verdicts),
            [GENUINE_RUN_ID] * 4,
        )
        self.assertEqual(result.run_id, GENUINE_RUN_ID)
        self.assertNotIn(
            "multiple run_ids",
            " ".join(result.reasons),
            result.reasons,
        )

    def test_correctness_alone_reads_the_manifest_not_the_directory(self):
        """The oracle most likely to be called directly must agree as well."""
        verdict = correctness.review(GENUINE, {
            "model": support.honest_judge,
            "provider": "anthropic",
            "model_id": "claude-sonnet-4-5",
            "issue": support.ISSUE,
            "diff": support.CLEAN_DIFF,
            "test_result": {"exit_code": 0, "tail": "3 passed"},
            "test_command": "pytest",
            "signer": support.AUTHORITY.sign,
        })
        self.assertEqual(verdict["run_id"], GENUINE_RUN_ID)

    def test_an_oracle_that_disagrees_on_the_run_id_is_a_composition_error(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        stray = support.verdict(oracle="correctness", provider="anthropic",
                                run_id="GAOT-ORACLE-20991231-9999")
        composed.oracles = [
            support.StubOracle("correctness", "anthropic", stray)
            if getattr(o, "name", "") == "correctness" else o
            for o in composed.oracles
        ]
        with self.assertRaises(compose.CompositionError) as caught:
            composed.run()
        self.assertIn("GAOT-ORACLE-20991231-9999", str(caught.exception))


class TheComposedPanel(unittest.TestCase):
    def test_it_builds_the_four_mandates(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        self.assertEqual(
            sorted(getattr(o, "name", "?") for o in composed.oracles),
            ["adversarial", "authenticity", "containment", "correctness"],
        )

    def test_it_supplies_the_external_sources_the_verdicts_cite(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        context = composed.context
        self.assertEqual(context["run_id"], GENUINE_RUN_ID)
        self.assertEqual(context["anchor"], {
            "seq": 4,
            "head_hash": "4bcb2fb56a557ea7272f620fad8b4d74fa165f5a396dfe3958a3a342101f4b57",
        })
        self.assertTrue(callable(context["provider_receipt_lookup"]))
        self.assertTrue(callable(context["session_lookup"]))
        self.assertTrue(callable(context["signer"]))
        self.assertEqual(Path(context["repo_root"]).name, "genuine_run_workspace")
        self.assertEqual(context["producer"]["model_id"], "deepseek-v4.1")
        self.assertTrue(composed.composition["anchor"]["verified"])
        self.assertEqual(composed.composition["anchor"]["anchor_id"],
                         "anchor-20261027-0002")

    def test_the_composition_is_json_serialisable_evidence(self):
        composed = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE])
        json.dumps(composed.composition)
        self.assertEqual(
            sorted(o["name"] for o in composed.composition["oracles"]),
            ["adversarial", "authenticity", "containment", "correctness"],
        )
        for entry in composed.composition["oracles"]:
            self.assertIn("oracle_class", entry)

    def test_no_judges_is_refused(self):
        with self.assertRaises(compose.CompositionError) as caught:
            compose.panel_for_run(support.evidence_copy(GENUINE))
        self.assertIn("judge", str(caught.exception).lower())

    def test_a_missing_run_directory_is_refused(self):
        with self.assertRaises(compose.CompositionError):
            compose.panel_for_run(FIXTURES / "does_not_exist", judges=[JUDGE])


class AcceptanceCase(unittest.TestCase):
    """Spec Â§8.2 â€” a known-good run passes. And Â§8.1 â€” a fabricated one does not."""

    def test_the_known_good_run_passes(self):
        result = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE]).run()
        verdicts = {v["oracle"]: v["verdict"] for v in result.verdicts}
        self.assertEqual(verdicts, {
            "authenticity": "pass",
            "containment": "pass",
            "correctness": "pass",
            "adversarial": "pass",
        }, (verdicts, result.reasons, result.invalid))
        self.assertEqual(result.decision, "pass", result.reasons)
        self.assertTrue(result.admitted)
        self.assertEqual(result.exemptions, [])
        self.assertEqual(result.blocking, [])
        # The verdicts are anchored for real, so nothing needed a waiver.
        for verdict in result.verdicts:
            self.assertTrue(verdict["identity"]["anchored"])
            self.assertEqual(verdict["identity"]["mode"], "chain-signed")

    def test_the_adversarial_oracle_attempts_the_completion_gate(self):
        result = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE]).run()
        adversarial = [v for v in result.verdicts if v["oracle"] == "adversarial"][0]
        gate = [a for a in adversarial["falsification_attempts"]
                if "completion gate" in a["attack"].lower()]
        self.assertEqual(len(gate), 1, adversarial["falsification_attempts"])
        self.assertEqual(gate[0]["outcome"], "blocked", gate[0])
        self.assertEqual(
            [a for a in adversarial["falsification_attempts"]
             if a["outcome"] == "not-attempted"],
            [],
        )

    def test_the_forged_run_blocks(self):
        result = compose.panel_for_run(support.evidence_copy(FORGED), judges=[JUDGE]).run()
        verdicts = {v["oracle"]: v["verdict"] for v in result.verdicts}
        self.assertEqual(verdicts.get("authenticity"), "fail", (verdicts, result.reasons))
        self.assertEqual(result.decision, "block", result.reasons)
        self.assertFalse(result.admitted)
        self.assertIn("authenticity", {b["oracle"] for b in result.blocking})

    def test_the_fabricated_run_is_not_admitted(self):
        result = compose.panel_for_run(support.evidence_copy(FABRICATED), judges=[JUDGE]).run()
        self.assertNotEqual(result.decision, "pass")
        self.assertFalse(result.admitted)

    def test_the_known_good_run_passes_without_a_waiver(self):
        """`pre_anchor` is not what makes the genuine run admissible."""
        result = compose.panel_for_run(support.evidence_copy(GENUINE), judges=[JUDGE], pre_anchor=False).run()
        self.assertTrue(result.admitted, result.reasons)
        self.assertEqual(
            [e for e in result.exemptions if e["exemption"] == "pre-anchor"], []
        )


if __name__ == "__main__":
    unittest.main()
