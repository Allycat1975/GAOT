"""Red tests for the verdict contract (spec §4).

Written before the module exists: cycle C1 — the happy path only.

Run: C:/Python313/python.exe -m unittest factory/oracle/tests/test_contract.py -v
"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import contract  # noqa: E402


def verdict(**overrides):
    """A minimal verdict that matches spec §4 exactly."""
    v = {
        "oracle": "adversarial",
        "mandate_version": "1.0.0",
        "prompt_sha256": "a" * 64,
        "model": {"provider": "anthropic", "model_id": "claude-sonnet-x"},
        "run_id": "GAOT-PRD-EXEC-20260909-R2",
        "verdict": "pass",
        "claims": [
            {
                "claim": "provider returned one completion for the unit",
                "source_of_truth": "provider_api",
                "result": "confirmed",
                "evidence": "receipt:7c1f0a",
            }
        ],
        "findings": [],
        "falsification_attempts": [
            {
                "attack": "regenerate the archive attestation locally",
                "outcome": "blocked",
                "note": "verifier refuses to sign its own attestation",
            }
        ],
        "confidence": None,
        "oracle_class": "model",
        "identity": {
            "signed_by": "canister:chain-key-v1",
            "signature": "sig:9f2c41d7e0",
            "anchored": True,
            "mode": "chain-signed",
        },
    }
    v.update(overrides)
    return v


class ContractHappyPath(unittest.TestCase):
    def test_valid_verdict_has_no_violations(self):
        self.assertEqual(contract.validate_verdict(verdict()), [])


class RequiredShape(unittest.TestCase):
    def test_each_missing_required_key_is_named(self):
        for key in contract.REQUIRED_KEYS:
            with self.subTest(missing=key):
                v = verdict()
                del v[key]
                violations = contract.validate_verdict(v)
                self.assertTrue(
                    any(key in msg for msg in violations),
                    "no violation names the missing key %r: %r" % (key, violations),
                )

    def test_verdict_must_be_exactly_one_of_four(self):
        for bad in ("PASS", "passed", "approved", "maybe", None, True):
            with self.subTest(bad=bad):
                violations = contract.validate_verdict(verdict(verdict=bad))
                self.assertTrue(
                    any("verdict" in msg for msg in violations),
                    "accepted verdict %r" % (bad,),
                )


class UncitedFindings(unittest.TestCase):
    def test_finding_without_location_is_invalid(self):
        v = verdict(
            findings=[
                {"severity": "HIGH", "quote": "rollback is decorative",
                 "why": "no test covers it", "fix": "add a test"}
            ]
        )
        violations = contract.validate_verdict(v)
        self.assertTrue(
            any("findings[0].location" in msg for msg in violations),
            violations,
        )

    def test_empty_location_is_invalid(self):
        v = verdict(
            findings=[
                {"severity": "HIGH", "location": "   ", "why": "vibes"}
            ]
        )
        self.assertTrue(
            any("findings[0].location" in msg
                for msg in contract.validate_verdict(v))
        )

    def test_finding_without_severity_is_invalid(self):
        v = verdict(findings=[{"location": "runner.py:1103", "why": "no guard"}])
        self.assertTrue(
            any("findings[0].severity" in msg
                for msg in contract.validate_verdict(v))
        )

    def test_cited_finding_is_valid(self):
        v = verdict(
            findings=[
                {"severity": "CRITICAL", "location": "runner.py:1103",
                 "quote": "target.write_bytes(...)", "why": "overwrites",
                 "fix": "refuse boundary '.'"}
            ]
        )
        self.assertEqual(contract.validate_verdict(v), [])

    def test_findings_must_be_a_list(self):
        violations = contract.validate_verdict(verdict(findings={"severity": "LOW"}))
        self.assertTrue(any("findings" in msg for msg in violations))



class CalibratedConfidence(unittest.TestCase):
    def test_float_without_calibration_is_a_violation(self):
        violations = contract.validate_verdict(verdict(confidence=0.87))
        self.assertTrue(any("confidence" in m for m in violations), violations)
        self.assertTrue(any("calibrat" in m.lower() for m in violations), violations)

    def test_null_confidence_without_calibration_is_valid(self):
        self.assertEqual(contract.validate_verdict(verdict(confidence=None)), [])

    def test_float_with_calibration_id_is_valid(self):
        v = verdict(confidence=0.87, calibration_id="cal-2026-01-jev-auc")
        self.assertEqual(contract.validate_verdict(v), [])

    def test_calibration_id_on_model_is_honoured(self):
        v = verdict(confidence=0.71)
        v["model"] = {"provider": "openai", "model_id": "gpt-x",
                      "calibration_id": "cal-2026-02"}
        self.assertEqual(contract.validate_verdict(v), [])

    def test_bool_is_not_a_confidence(self):
        self.assertTrue(
            any("confidence" in m
                for m in contract.validate_verdict(verdict(confidence=True)))
        )

    def test_non_numeric_confidence_is_a_violation(self):
        v = verdict(confidence="high", calibration_id="cal-2026-01")
        self.assertTrue(
            any("confidence" in m for m in contract.validate_verdict(v))
        )

    def test_calibrated_but_out_of_range_is_a_violation(self):
        v = verdict(confidence=1.4, calibration_id="cal-2026-01")
        self.assertTrue(
            any("confidence" in m for m in contract.validate_verdict(v))
        )


class SignedIdentity(unittest.TestCase):
    def test_free_text_produced_by_is_rejected(self):
        v = verdict(identity={"produced_by": "adversarial-oracle v1 (read-only)"})
        violations = contract.validate_verdict(v)
        self.assertTrue(any("produced_by" in m for m in violations), violations)
        self.assertTrue(any("signature" in m for m in violations), violations)

    def test_produced_by_alongside_a_real_identity_is_still_rejected(self):
        v = verdict(
            identity={
                "produced_by": "oracle-service",
                "signed_by": "canister:chain-key-v1",
                "signature": "sig:9f2c41d7e0",
            }
        )
        self.assertTrue(
            any("produced_by" in m for m in contract.validate_verdict(v))
        )

    def test_empty_identity_names_both_missing_parts(self):
        violations = contract.validate_verdict(verdict(identity={}))
        self.assertTrue(any("signed_by" in m for m in violations), violations)
        self.assertTrue(any("signature" in m for m in violations), violations)

    def test_blank_signed_by_is_rejected(self):
        v = verdict(identity={"signed_by": "  ", "signature": "sig:9f2c41d7e0"})
        self.assertTrue(
            any("signed_by" in m for m in contract.validate_verdict(v))
        )

    def test_placeholder_signature_is_rejected(self):
        for placeholder in ("unsigned", "none", "n/a", "TODO", ""):
            with self.subTest(signature=placeholder):
                v = verdict(
                    identity={"signed_by": "canister:chain-key-v1",
                              "signature": placeholder}
                )
                self.assertTrue(
                    any("signature" in m for m in contract.validate_verdict(v)),
                    "accepted placeholder signature %r" % (placeholder,),
                )

    def test_non_mapping_identity_is_rejected(self):
        v = verdict(identity="signed by the adversarial oracle")
        self.assertTrue(
            any("identity" in m for m in contract.validate_verdict(v))
        )


def body_digest(v: dict) -> str:
    """sha256 over canonical JSON of the verdict without its identity block."""
    body = {k: value for k, value in v.items() if k != "identity"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AnchoredIdentity(unittest.TestCase):
    """Spec O-08: a digest of your own verdict is a checksum, not an identity."""

    def test_anchored_and_mode_are_required(self):
        v = verdict()
        for key in ("anchored", "mode"):
            del v["identity"][key]
        violations = contract.validate_verdict(v)
        self.assertTrue(any("identity.anchored" in m for m in violations), violations)
        self.assertTrue(any("identity.mode" in m for m in violations), violations)

    def test_anchored_must_be_a_boolean(self):
        for bad in (None, "true", 1, "false"):
            with self.subTest(anchored=bad):
                violations = contract.validate_verdict(verdict(identity={
                    "signed_by": "canister:chain-key-v1",
                    "signature": "sig:9f2c41d7e0",
                    "anchored": bad,
                    "mode": "chain-signed",
                }))
                self.assertTrue(any("identity.anchored" in m for m in violations), violations)

    def test_mode_must_be_one_of_three(self):
        for bad in ("self", "signed", "", None):
            with self.subTest(mode=bad):
                violations = contract.validate_verdict(verdict(identity={
                    "signed_by": "canister:chain-key-v1",
                    "signature": "sig:9f2c41d7e0",
                    "anchored": True,
                    "mode": bad,
                }))
                self.assertTrue(any("identity.mode" in m for m in violations), violations)

    def test_a_digest_only_identity_cannot_be_reported_as_anchored(self):
        v = verdict(identity={
            "signed_by": "unanchored:no-chain-key",
            "signature": "digest-sha256:" + "c" * 64,
            "anchored": True,
            "mode": "digest-only",
        })
        violations = contract.validate_verdict(v)
        self.assertTrue(any("anchored" in m and "false" in m for m in violations), violations)

    def test_an_unanchored_identity_cannot_be_reported_as_anchored(self):
        v = verdict(identity={
            "signed_by": "unanchored:no-chain-key",
            "signature": "sig:nothing-signed-this",
            "anchored": True,
            "mode": "unanchored",
        })
        violations = contract.validate_verdict(v)
        self.assertTrue(any("anchored" in m for m in violations), violations)

    def test_chain_signed_must_be_anchored(self):
        v = verdict(identity={
            "signed_by": "canister:chain-key-v1",
            "signature": "sig:9f2c41d7e0",
            "anchored": False,
            "mode": "chain-signed",
        })
        violations = contract.validate_verdict(v)
        self.assertTrue(any("chain-signed" in m for m in violations), violations)

    def test_chain_signed_with_its_own_body_digest_is_rejected(self):
        """The laundering: relabel a self-checksum as a chain signature."""
        v = verdict(identity={
            "signed_by": "canister:chain-key-v1",
            "signature": "digest-sha256:" + body_digest(verdict()),
            "anchored": True,
            "mode": "chain-signed",
        })
        violations = contract.validate_verdict(v)
        self.assertTrue(any("own body digest" in m for m in violations), violations)

    def test_chain_signed_with_its_own_bare_body_digest_is_rejected(self):
        v = verdict(identity={
            "signed_by": "canister:chain-key-v1",
            "signature": body_digest(verdict()),
            "anchored": True,
            "mode": "chain-signed",
        })
        violations = contract.validate_verdict(v)
        self.assertTrue(any("own body digest" in m for m in violations), violations)

    def test_an_honest_digest_only_identity_is_valid(self):
        v = verdict(identity={
            "signed_by": "unanchored:no-chain-key",
            "signature": "digest-sha256:" + body_digest(verdict()),
            "anchored": False,
            "mode": "digest-only",
        })
        self.assertEqual(contract.validate_verdict(v), [])

    def test_an_externally_signed_identity_is_valid(self):
        self.assertEqual(contract.validate_verdict(verdict()), [])


class OracleClass(unittest.TestCase):
    def test_oracle_class_is_required(self):
        v = verdict()
        del v["oracle_class"]
        violations = contract.validate_verdict(v)
        self.assertTrue(any("oracle_class" in m for m in violations), violations)

    def test_oracle_class_is_model_or_deterministic(self):
        for bad in ("judge", "", None, True):
            with self.subTest(oracle_class=bad):
                violations = contract.validate_verdict(verdict(oracle_class=bad))
                self.assertTrue(any("oracle_class" in m for m in violations), violations)

    def test_a_deterministic_oracle_is_valid_without_a_provider_family(self):
        v = verdict(oracle_class="deterministic")
        v["model"] = {"provider": "deterministic", "model_id": "containment-static/1"}
        self.assertEqual(contract.validate_verdict(v), [])

    def test_a_deterministic_oracle_may_declare_a_null_model(self):
        """Spec §4: `model` is null when the oracle is deterministic, and that is valid."""
        v = verdict(oracle_class="deterministic", model=None)
        self.assertEqual(contract.validate_verdict(v), [])

    def test_a_model_oracle_may_not_declare_a_null_model(self):
        """A judgement oracle must say what it ran on; null is not a declaration."""
        violations = contract.validate_verdict(verdict(oracle_class="model", model=None))
        self.assertTrue(any("model" in m for m in violations), violations)


class NestedShape(unittest.TestCase):
    def test_model_must_name_provider_and_model_id(self):
        for field in ("provider", "model_id"):
            with self.subTest(field=field):
                v = verdict()
                v["model"] = {"provider": "anthropic", "model_id": "claude-x"}
                del v["model"][field]
                self.assertTrue(
                    any("model.%s" % field in m
                        for m in contract.validate_verdict(v)),
                    "accepted a model block with no %s" % field,
                )

    def test_model_must_be_a_mapping(self):
        self.assertTrue(
            any("model" in m
                for m in contract.validate_verdict(verdict(model="claude")))
        )

    def test_prompt_sha256_must_be_a_hash(self):
        for bad in ("the prompt I used", "", "abc123", "z" * 64):
            with self.subTest(value=bad):
                self.assertTrue(
                    any("prompt_sha256" in m
                        for m in contract.validate_verdict(
                            verdict(prompt_sha256=bad))),
                    "accepted prompt_sha256 %r" % (bad,),
                )

    def test_prompt_sha256_accepts_a_prefixed_hash(self):
        self.assertEqual(
            contract.validate_verdict(verdict(prompt_sha256="sha256:" + "b" * 64)),
            [],
        )

    def test_claim_without_evidence_is_a_violation(self):
        v = verdict(claims=[{
            "claim": "provider returned 200",
            "source_of_truth": "provider_api",
            "result": "confirmed",
            "evidence": "",
        }])
        self.assertTrue(
            any("claims[0].evidence" in m for m in contract.validate_verdict(v))
        )

    def test_claim_enums_are_enforced(self):
        base = {
            "claim": "git remote has the commit",
            "source_of_truth": "git_remote",
            "result": "confirmed",
            "evidence": "git:4f2a1c",
        }
        cases = {
            "claims[0].source_of_truth": dict(base, source_of_truth="vibes"),
            "claims[0].result": dict(base, result="probably"),
        }
        for expected, claim in cases.items():
            with self.subTest(expected=expected):
                violations = contract.validate_verdict(verdict(claims=[claim]))
                self.assertTrue(any(expected in m for m in violations), violations)

    def test_claim_missing_required_key_is_named(self):
        v = verdict(claims=[{"claim": "provider returned 200"}])
        violations = contract.validate_verdict(v)
        for key in ("source_of_truth", "result", "evidence"):
            self.assertTrue(
                any(key in m for m in violations),
                "no violation names claims[0].%s: %r" % (key, violations),
            )

    def test_falsification_outcome_enum_is_enforced(self):
        v = verdict(falsification_attempts=[
            {"attack": "replay the receipt", "outcome": "gave up"}
        ])
        self.assertTrue(
            any("falsification_attempts[0].outcome" in m
                for m in contract.validate_verdict(v))
        )

    def test_scalar_fields_must_be_non_empty_strings(self):
        for field in ("oracle", "mandate_version", "run_id"):
            with self.subTest(field=field):
                self.assertTrue(
                    any(field in m
                        for m in contract.validate_verdict(verdict(**{field: ""}))),
                    "accepted an empty %s" % field,
                )

    def test_extra_keys_are_tolerated(self):
        v = verdict(schema="oracle-verdict/1.1", ground_truth_sources=["fs"])
        v["model"]["context_window"] = 200000
        v["claims"][0]["note"] = "receipt parsed"
        v["findings"] = [{
            "severity": "LOW", "location": "runner.py:1103",
            "quote": "x", "why": "y", "fix": "z", "confidence": 0.2,
        }]
        self.assertEqual(contract.validate_verdict(v), [])

    def test_verdict_survives_json_round_trip(self):
        import json

        v = verdict()
        self.assertEqual(contract.validate_verdict(json.loads(json.dumps(v))), [])


if __name__ == "__main__":
    unittest.main()
