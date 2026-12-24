"""Integration: the four oracles wired together, and the forged-receipt fixture.

Two things only a cross-module test can prove:

* the panel admits a four-oracle set when the judges are not the producer
  (spec O-07, reissued 2026-10-27), and
* the authenticity oracle rejects a receipt whose lookup resolves while the body
  it returns belongs to a different call — the fabrication that did its homework.

Run: C:/Python313/python.exe -m unittest factory/oracle/tests/test_integration.py -v
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import adversarial, authenticity, containment, contract, correctness  # noqa: E402
from factory.oracle import panel  # noqa: E402

FIXTURES = HERE.parent / "fixtures"
GENUINE = FIXTURES / "genuine_run"
FORGED = FIXTURES / "forged_run"

#: The worker that produced the run. The judges must not share its family.
PRODUCER = {"provider": "deepseek", "model_id": "deepseek-v4.1-flash"}
#: The judge family. Different from the producer, which is the load-bearing rule.
JUDGE_PROVIDER = "anthropic"
JUDGE_MODEL = "claude-sonnet-4-5"

CLEAN_DIFF = """diff --git a/src/importer.py b/src/importer.py
--- a/src/importer.py
+++ b/src/importer.py
@@ -8,6 +8,9 @@ def parse_row(line):
     fields = line.split(",")
     if fields and fields[-1] == "":
         return None
+    if len(fields) != EXPECTED_FIELDS:
+        raise ValueError("unexpected field count")
     return fields
"""
CONTROLS = [{
    "id": "C-IMP-01",
    "file": "src/importer.py",
    "line": 8,
    "ruling_node": "rulings/parser-bounds-2026-10-20",
    "description": "a malformed row is rejected, never parsed",
}]


def honest_judge(prompt, payload):
    """A judge that found nothing: it exists to exercise the wiring, not the model."""
    return {
        "verdict": "pass",
        "findings": [],
        "claims": [{
            "claim": "the change addresses the issue and adds a failing-input guard",
            "source_of_truth": "contract",
            "result": "confirmed",
            "evidence": "src/importer.py:11",
        }],
        "falsification_attempts": [],
    }


def lookup_from_fixture(run_dir: Path):
    """A provider store backed by the run's own declared lookup file."""
    entries = json.loads((run_dir / "provider_lookup.json").read_text(encoding="utf-8"))["entries"]

    def lookup(receipt):
        entry = entries.get(str(receipt.get("receipt_id")))
        if not isinstance(entry, dict):
            return None
        body = entry.get("response_body")
        return json.loads(body) if isinstance(body, str) else body

    return lookup


def provider_claims(verdict):
    return [c for c in verdict["claims"] if "provider_receipt" in c["claim"]]


class ForgedReceiptFixture(unittest.TestCase):
    """The lookup resolves; the body describes a different call. Not a pass."""

    def setUp(self):
        self.assertTrue(FORGED.is_dir(), "missing fixture: %s" % FORGED)

    def test_authenticity_fails_with_a_contradicted_provider_claim(self):
        verdict = authenticity.review(FORGED, {"provider_receipt_lookup": lookup_from_fixture(FORGED)})

        claims = provider_claims(verdict)
        self.assertTrue(claims, "no provider_receipt claim in %r" % (verdict["claims"],))
        self.assertEqual(claims[0]["result"], "contradicted", claims[0])
        self.assertEqual(verdict["verdict"], "fail")
        self.assertIn("created", claims[0]["evidence"])
        self.assertTrue(
            any(f["severity"] == "CRITICAL" for f in verdict["findings"]),
            verdict["findings"],
        )

    def test_the_genuine_fixture_is_not_accused_by_the_same_check(self):
        verdict = authenticity.review(GENUINE, {"provider_receipt_lookup": lookup_from_fixture(GENUINE)})
        claims = provider_claims(verdict)
        self.assertTrue(claims)
        self.assertEqual(claims[0]["result"], "confirmed", claims[0])


class FourOraclePanel(unittest.TestCase):
    """Spec O-07: the judge must not be the producer, and every oracle runs."""

    def build_oracles(self):
        return [
            authenticity,
            containment,
            adversarial.bind(JUDGE_PROVIDER, JUDGE_MODEL, honest_judge),
            correctness.bind(JUDGE_PROVIDER, JUDGE_MODEL, honest_judge),
        ]

    def context(self, **extra):
        ctx = {
            "producer": dict(PRODUCER),
            "pre_anchor": True,
            "run_id": "GAOT-ORACLE-20261027-0002",
            "diff": CLEAN_DIFF,
            "controls": CONTROLS,
            "issue": "the importer accepts a row with the wrong field count",
            "test_result": {"exit_code": 0, "tail": "3 passed"},
            "test_command": "python -m pytest tests/test_importer.py",
            "provider_receipt_lookup": lookup_from_fixture(GENUINE),
            "workspace_root": FIXTURES / "genuine_run_workspace",
        }
        ctx.update(extra)
        return ctx

    def test_all_four_run_and_every_verdict_is_contract_valid(self):
        result = panel.run_panel(self.build_oracles(), GENUINE, self.context())

        self.assertEqual(len(result.invalid), 0, result.invalid)
        self.assertEqual(
            sorted(v["oracle"] for v in result.verdicts),
            ["adversarial", "authenticity", "containment", "correctness"],
        )
        for verdict in result.verdicts:
            self.assertEqual(contract.validate_verdict(verdict), [], verdict["oracle"])
            self.assertEqual(verdict["oracle_class"], verdict["oracle_class"].strip())
            self.assertIn(verdict["identity"]["mode"], {"unanchored", "digest-only", "chain-signed"})
            self.assertIsInstance(verdict["identity"]["anchored"], bool)
        self.assertEqual(result.producer["provider"], "deepseek")
        self.assertIn(result.decision, {"pass", "block", "inconclusive"})

    def test_the_pre_anchor_corpus_records_its_exemption_by_name(self):
        result = panel.run_panel(self.build_oracles(), GENUINE, self.context())

        self.assertTrue(result.pre_anchor)
        self.assertTrue(result.exemptions, "an exempted unanchored verdict must be named")
        for exemption in result.exemptions:
            self.assertEqual(exemption["exemption"], "pre-anchor")
            self.assertIn(exemption["oracle"], {"adversarial", "correctness",
                                                "authenticity", "containment"})
        # Pre-anchor is an exemption on identity only: it never makes an unanchored
        # verdict a pass.
        self.assertFalse(any(b["verdict"] == "unanchored-identity" for b in result.blocking))

    def test_a_callable_model_in_the_shared_context_does_not_break_the_panel(self):
        """The panel hands one context to every oracle, and judges bind a callable model.

        authenticity copied that callable into its own verdict, so the verdict could not
        be serialised and the panel recorded the oracle as invalid with `TypeError:
        Object of type function is not JSON serializable` — a deterministic oracle
        failing because a *judge* had a model bound.
        """
        result = panel.run_panel(
            self.build_oracles(), GENUINE, self.context(model=honest_judge)
        )
        self.assertEqual(result.invalid, [], result.invalid)
        by_name = {v["oracle"]: v for v in result.verdicts}
        self.assertIn("authenticity", by_name)
        self.assertIsNone(by_name["authenticity"]["model"])
        self.assertEqual(by_name["authenticity"]["oracle_class"], "deterministic")
        json.dumps(result.to_dict())

    def test_the_same_panel_blocks_unanchored_identities_after_p0(self):
        ctx = self.context()
        del ctx["pre_anchor"]
        result = panel.run_panel(self.build_oracles(), GENUINE, ctx)

        self.assertFalse(result.pre_anchor)
        self.assertEqual(result.exemptions, [])
        self.assertTrue(
            any(b["verdict"] == "unanchored-identity" for b in result.blocking),
            result.blocking,
        )
        self.assertNotEqual(result.decision, "pass")
        self.assertFalse(result.admitted)


if __name__ == "__main__":
    unittest.main()
