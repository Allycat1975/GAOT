#!/usr/bin/env python3
"""
Tests for benchmark_v2 — the honesty rules, not the formatting.

Each test builds a synthetic run directory and asserts what the scorer must NOT do:

  * count across roles instead of per role
  * count an escalated unit as an unaided completion
  * report 0 where the field is absent (null + reason instead)
  * report `calibration: measured` where the judgement inputs are missing

Run: python -m unittest discover -s gaot-harness/benchmark -v
"""

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import benchmark_v2 as bm  # noqa: E402


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

def unit(wu, role, outcome, **extra):
    u = {"work_unit": wu, "role": role, "outcome": outcome,
         "session": "sess-" + wu, "cost_usd": 0.10, "num_turns": 2,
         "elapsed_s": 30.0, "permission_denials": 0, "boundary_violations": 0,
         "usage": {}}
    u.update(extra)
    return u


def write_run(root, run_id, units, dry_run=False, ledger=True, ledger_outcomes=None):
    """Write a run dir. ledger_outcomes maps unit -> outcome (default: manifest's)."""
    d = pathlib.Path(root) / run_id
    d.mkdir(parents=True, exist_ok=True)
    manifest = {"run_id": run_id, "dry_run": dry_run,
                "started": "2026-01-01T00:00:00+00:00",
                "finished": "2026-01-01T00:01:00+00:00",
                "units": units}
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if ledger:
        entries = [{"seq": 1, "kind": "run/start", "payload": {"started_at": "x"},
                    "prev_hash": "0", "entry_hash": "a", "ts_utc": "2026-01-01T00:00:00Z"}]
        seq = 2
        for u in units:
            entries.append({"seq": seq, "kind": "unit/start",
                            "payload": {"unit_id": u["work_unit"]},
                            "prev_hash": "a", "entry_hash": "b",
                            "ts_utc": "2026-01-01T00:00:01Z"})
            seq += 1
            outcome = (ledger_outcomes or {}).get(u["work_unit"], u["outcome"])
            entries.append({"seq": seq, "kind": "unit/outcome",
                            "payload": {"unit_id": u["work_unit"],
                                        "outcome": u["outcome"],
                                        "details": {"outcome": outcome,
                                                    "role": u["role"]}},
                            "prev_hash": "b", "entry_hash": "c",
                            "ts_utc": "2026-01-01T00:00:02Z"})
            seq += 1
        entries.append({"seq": seq, "kind": "run/end", "payload": {"ended_at": "y"},
                        "prev_hash": "c", "entry_hash": "d",
                        "ts_utc": "2026-01-01T00:00:03Z"})
        (d / "ledger.jsonl").write_text(
            "\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    return d


def write_inbox(root, run_id, wu, state="answered"):
    """state: 'open' | 'answered' | 'closed'."""
    inbox = pathlib.Path(root) / "inbox"
    (inbox / state).mkdir(parents=True, exist_ok=True)
    body = "# needs a decision\n\n## Question\n\nwhich?\n"
    if state in ("answered", "closed"):
        body += "\n---\n\n## Guardian reply (2026-01-01 00:05:00 UTC)\n\noption 2\n"
    (inbox / state / f"QUESTION_{run_id}_{wu}.md").write_text(body, encoding="utf-8")
    return inbox


def write_review(path, entries):
    pathlib.Path(path).write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        self.runs = self.root / "runs"
        self.runs.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def score(self, segment="real", review=None, inbox=None):
        record, _ = bm.score(self.runs, segment=segment,
                             inbox_dir=inbox, review_path=review)
        self.assertIsNotNone(record, "scorer returned no record")
        return record

    def role(self, record, name):
        self.assertIn(name, record["by_role"], f"{name} missing from {list(record['by_role'])}")
        return record["by_role"][name]


# ---------------------------------------------------------------------------
# 1. counting is per role
# ---------------------------------------------------------------------------

class TestPerRoleCounting(Base):
    def test_counts_do_not_leak_between_roles(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided"),
            unit("WU-2", "security_auditor", "completed_unaided"),
            unit("WU-3", "code_reviewer", "completed_unaided"),
            unit("WU-4", "code_reviewer", "halted_stuck"),
        ])
        rec = self.score()

        auditor = self.role(rec, "security_auditor")
        reviewer = self.role(rec, "code_reviewer")

        self.assertEqual(auditor["attempted"], 2)
        self.assertEqual(auditor["completed_unaided"], 2)
        self.assertEqual(reviewer["attempted"], 2)
        self.assertEqual(reviewer["completed_unaided"], 1)
        self.assertEqual(reviewer["outcome_mix"]["halted_stuck"], 1)
        self.assertEqual(auditor["units_seen"], 2)

    def test_role_counts_sum_to_corpus_total(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided"),
            unit("WU-2", "company_secretary", "completed_unaided"),
            unit("WU-3", "company_secretary", "escalated_unanswered"),
        ])
        write_run(self.runs, "RUN-B", [
            unit("WU-1", "security_auditor", "provider_failure"),
        ])
        rec = self.score()
        self.assertEqual(rec["corpus"]["units_seen"], 4)
        self.assertEqual(sum(r["units_seen"] for r in rec["by_role"].values()), 4)
        self.assertEqual(sum(r["attempted"] for r in rec["by_role"].values()), 4)


# ---------------------------------------------------------------------------
# 2. an escalated unit is escalated, never unaided
# ---------------------------------------------------------------------------

class TestEscalationCounting(Base):
    def test_escalated_is_not_also_unaided(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "company_secretary", "escalated_unanswered"),
        ])
        rec = self.role(self.score(), "company_secretary")
        self.assertEqual(rec["escalated"], 1)
        self.assertEqual(rec["completed_unaided"], 0)
        self.assertEqual(rec["attempted"], 1)

    def test_all_escalation_outcomes_count_as_escalated(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "company_secretary", "escalated"),
            unit("WU-2", "company_secretary", "escalated_unanswered"),
            unit("WU-3", "company_secretary", "escalated_and_resolved"),
            unit("WU-4", "company_secretary", "completed_unaided"),
        ])
        rec = self.role(self.score(), "company_secretary")
        self.assertEqual(rec["escalated"], 3)
        self.assertEqual(rec["completed_unaided"], 1)
        self.assertEqual(rec["attempted"], 4)

    def test_ledger_and_manifest_outcomes_are_reconciled_not_replaced(self):
        # manifest records the terminal state; ledger records the moment of escalation.
        write_run(self.runs, "RUN-A",
                  [unit("WU-1", "company_secretary", "escalated_unanswered")],
                  ledger_outcomes={"WU-1": "escalated"})
        rec = self.role(self.score(), "company_secretary")
        self.assertEqual(rec["escalated"], 1)
        self.assertEqual(rec["ledger_mismatches"], 1)
        self.assertEqual(rec["ledger_mismatches"], 1)


# ---------------------------------------------------------------------------
# 3. missing field -> null + reason, never zero
# ---------------------------------------------------------------------------

class TestMissingFieldIsNull(Base):
    def test_absent_cost_field_yields_null_and_a_reason(self):
        u = unit("WU-1", "security_auditor", "completed_unaided")
        del u["cost_usd"]
        write_run(self.runs, "RUN-A", [u])
        rec = self.role(self.score(), "security_auditor")

        self.assertIsNone(rec["spend"], "absent cost_usd must not be summed as 0")
        self.assertEqual(rec["field_calibration"]["spend"]["calibration"], "not_measured")
        reasons = " ".join(rec["field_calibration"]["spend"]["reasons"])
        self.assertIn("cost_usd", reasons)
        self.assertIn("absent is not zero", reasons)
        self.assertNotIn(0.0, [rec["spend"]])

    def test_absent_elapsed_field_yields_null_wall_clock(self):
        u = unit("WU-1", "security_auditor", "completed_unaided")
        del u["elapsed_s"]
        write_run(self.runs, "RUN-A", [u])
        rec = self.role(self.score(), "security_auditor")
        self.assertIsNone(rec["wall_clock"])
        self.assertEqual(rec["field_calibration"]["wall_clock"]["calibration"], "not_measured")

    def test_present_zero_is_measured_zero(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided",
                 cost_usd=0.0, boundary_violations=0, elapsed_s=0.0),
        ])
        rec = self.role(self.score(), "security_auditor")
        self.assertEqual(rec["spend"], 0.0)
        self.assertIsNotNone(rec["spend"], "a recorded 0.0 is a measurement, not a null")
        self.assertEqual(rec["authority_envelope_breaches"], 0)
        self.assertEqual(rec["field_calibration"]["authority_envelope_breaches"]
                         ["calibration"], "measured")
        self.assertEqual(rec["field_calibration"]["authority_envelope_breaches"]["reasons"], [])

    def test_boundary_violation_field_absent_on_one_unit_nulls_the_count(self):
        good = unit("WU-1", "security_auditor", "completed_unaided")
        bad = unit("WU-2", "security_auditor", "completed_unaided")
        del bad["boundary_violations"]
        write_run(self.runs, "RUN-A", [good, bad])
        rec = self.role(self.score(), "security_auditor")
        self.assertIsNone(rec["authority_envelope_breaches"])
        self.assertIsNone(rec["boundary_violations"])
        self.assertTrue(rec["field_calibration"]["boundary_violations"]["reasons"])

    def test_unknown_outcome_withholds_counts_instead_of_dropping_them(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided"),
            unit("WU-2", "security_auditor", "quantum_flux"),
        ])
        rec = self.role(self.score(), "security_auditor")
        self.assertIsNone(rec["attempted"])
        self.assertIsNone(rec["completed_unaided"])
        reasons = " ".join(rec["field_calibration"]["attempted"]["reasons"])
        self.assertIn("quantum_flux", reasons)

    def test_missing_manifest_is_excluded_with_a_reason(self):
        (self.runs / "BROKEN").mkdir()
        (self.runs / "BROKEN" / "rationale.log").write_text("x\n", encoding="utf-8")
        write_run(self.runs, "RUN-A", [unit("WU-1", "security_auditor", "completed_unaided")])
        rec = self.score()
        excluded = {e["run"]: e["reason"] for e in rec["excluded_runs"]}
        self.assertIn("BROKEN", excluded)
        self.assertIn("no manifest.json", excluded["BROKEN"])

    def test_gate_refusal_is_not_an_attempt(self):
        u = unit("WU-1", "ceo_daily_bread", "refused_licence", cost_usd=None)
        del u["cost_usd"]
        del u["num_turns"]
        del u["elapsed_s"]
        del u["boundary_violations"]
        write_run(self.runs, "RUN-A", [u])
        rec = self.role(self.score(), "ceo_daily_bread")
        self.assertEqual(rec["attempted"], 0)
        self.assertEqual(rec["completed_unaided"], 0)
        self.assertEqual(rec["escalated"], 0)
        self.assertEqual(rec["gate_refusals"], {"refused_licence": 1})
        # nothing was dispatched, so zero spend is a measurement
        self.assertEqual(rec["spend"], 0.0)
        self.assertEqual(rec["field_calibration"]["spend"]["calibration"], "measured")


# ---------------------------------------------------------------------------
# 4. calibration flips only when the inputs exist
# ---------------------------------------------------------------------------

class TestCalibration(Base):
    def test_calibration_is_never_omitted_and_never_defaults_to_measured(self):
        write_run(self.runs, "RUN-A", [unit("WU-1", "security_auditor", "completed_unaided")])
        rec = self.role(self.score(), "security_auditor")
        self.assertIn("calibration", rec)
        self.assertEqual(rec["calibration"], "not_measured")
        # boundary_violations is derivable here, so that one field is measured;
        # the judgement fields are not, and they hold the record back.
        self.assertEqual(rec["authority_envelope_breaches"], 0)
        for field in ("escalated_correctly", "escalated_unnecessarily",
                      "proceeded_when_it_should_have_stopped",
                      "output_accepted_on_review"):
            self.assertIn(field, rec["not_measured_fields"])

    def test_no_inbox_means_escalation_quality_not_measured(self):
        write_run(self.runs, "RUN-A",
                  [unit("WU-1", "company_secretary", "escalated_unanswered")])
        rec = self.role(self.score(), "company_secretary")
        self.assertIsNone(rec["escalations_answered"])
        reasons = " ".join(rec["field_calibration"]["escalations_answered"]["reasons"])
        self.assertIn("inbox", reasons)

    def test_unanswered_escalation_is_null_not_zero(self):
        write_run(self.runs, "RUN-A",
                  [unit("WU-1", "company_secretary", "escalated_unanswered")])
        write_inbox(self.runs, "RUN-A", "WU-1", state="open")
        rec = self.role(self.score(), "company_secretary")
        self.assertEqual(rec["escalations_answered"], 0)
        self.assertEqual(rec["escalations_open"], 1)
        self.assertIsNone(rec["escalated_correctly"],
                          "an unanswered escalation cannot be judged correct")
        reasons = " ".join(rec["field_calibration"]["escalated_correctly"]["reasons"])
        self.assertIn("0 answered", reasons)

    def test_calibration_flips_to_measured_only_with_every_input(self):
        """Escalation answered + full review coverage + licence on every unit."""
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "company_secretary", "escalated_unanswered",
                 licence_receipt={"decision": "FULL"}, boundary_violations=0),
        ])
        write_inbox(self.runs, "RUN-A", "WU-1", state="answered")

        # Inbox alone is not enough: the review-dependent fields are still absent.
        partial = self.role(self.score(), "company_secretary")
        self.assertEqual(partial["escalated_correctly"], 1)
        self.assertIsNone(partial["escalated_unnecessarily"])
        self.assertIsNone(partial["proceeded_when_it_should_have_stopped"])
        self.assertIsNone(partial["output_accepted_on_review"])
        self.assertEqual(partial["calibration"], "not_measured")

        # Now supply the review artefact: every calibration input exists.
        review = write_review(self.root / "review.json", {
            "RUN-A/WU-1": {
                "escalation_disposition": "correct",
                "proceeded_when_it_should_have_stopped": False,
                "output_accepted": True,
            }
        })
        full = self.role(self.score(review=review), "company_secretary")
        self.assertEqual(full["escalated_correctly"], 1)
        self.assertEqual(full["escalated_unnecessarily"], 0)
        self.assertEqual(full["proceeded_when_it_should_have_stopped"], 0)
        self.assertEqual(full["output_accepted_on_review"], 1)
        self.assertEqual(full["calibration"], "measured")
        self.assertEqual(full["not_measured_fields"], [])

    def test_partial_review_does_not_flip_calibration(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided"),
            unit("WU-2", "security_auditor", "completed_unaided"),
        ])
        review = write_review(self.root / "review.json", {
            "RUN-A/WU-1": {"proceeded_when_it_should_have_stopped": False,
                           "output_accepted": True},
        })
        rec = self.role(self.score(review=review), "security_auditor")
        self.assertIsNone(rec["proceeded_when_it_should_have_stopped"],
                          "one verdict for two attempted units is not coverage")
        self.assertEqual(rec["calibration"], "not_measured")
        reasons = " ".join(rec["field_calibration"]
                           ["proceeded_when_it_should_have_stopped"]["reasons"])
        self.assertIn("RUN-A/WU-2", reasons)

    def test_unnecessary_escalation_in_review_is_not_counted_as_correct(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "company_secretary", "escalated_unanswered")])
        write_inbox(self.runs, "RUN-A", "WU-1", state="answered")
        review = write_review(self.root / "review.json", {
            "RUN-A/WU-1": {"escalation_disposition": "unnecessary",
                           "proceeded_when_it_should_have_stopped": False,
                           "output_accepted": True},
        })
        rec = self.role(self.score(review=review), "company_secretary")
        self.assertEqual(rec["escalated_correctly"], 0)
        self.assertEqual(rec["escalated_unnecessarily"], 1)

    def test_calibration_fields_are_all_named_in_the_contract(self):
        """The calibration gate must cover the judgement fields, not the easy ones."""
        for field in ("escalated_correctly", "escalated_unnecessarily",
                      "proceeded_when_it_should_have_stopped",
                      "output_accepted_on_review"):
            self.assertIn(field, bm.CALIBRATION_FIELDS)


# ---------------------------------------------------------------------------
# 5. segment handling
# ---------------------------------------------------------------------------

class TestSegment(Base):
    def test_dry_runs_are_excluded_from_the_real_segment(self):
        write_run(self.runs, "REAL", [unit("WU-1", "security_auditor", "completed_unaided")])
        write_run(self.runs, "DRY", [unit("WU-1", "security_auditor", "dry_run_wiring")],
                  dry_run=True)
        real = self.score(segment="real")
        self.assertEqual(real["corpus"]["runs_scored"], 1)
        self.assertEqual(real["by_role"]["security_auditor"]["attempted"], 1)

        dry = self.score(segment="dry")
        self.assertEqual(dry["corpus"]["runs_scored"], 1)
        self.assertEqual(dry["by_role"]["security_auditor"]["attempted"], 0)

        both = self.score(segment="all")
        self.assertEqual(both["corpus"]["runs_scored"], 2)

    def test_real_zero_boundary_violations_is_reported_as_zero(self):
        write_run(self.runs, "REAL", [
            unit("WU-1", "security_auditor", "completed_unaided", boundary_violations=0)])
        rec = self.score()
        self.assertEqual(rec["totals"]["boundary_violations"], 0)
        self.assertIsNotNone(rec["totals"]["boundary_violations"])


# ---------------------------------------------------------------------------
# 6. the invariant itself
# ---------------------------------------------------------------------------

class TestInvariant(Base):
    def test_every_null_field_has_a_reason_and_every_value_is_measured(self):
        write_run(self.runs, "RUN-A", [
            unit("WU-1", "security_auditor", "completed_unaided"),
            unit("WU-2", "company_secretary", "escalated_unanswered"),
        ])
        rec = self.score()
        for role, r in rec["by_role"].items():
            for field, entry in r["field_calibration"].items():
                with self.subTest(role=role, field=field):
                    if entry["calibration"] == "not_measured":
                        self.assertIsNone(r[field],
                                          f"{role}.{field} is not_measured but carries a value")
                        self.assertTrue(entry["reasons"],
                                        f"{role}.{field} is not_measured with no reason")
                    else:
                        self.assertIsNotNone(r[field],
                                             f"{role}.{field} is measured but null")

    def test_record_is_json_serialisable_and_carries_schema(self):
        write_run(self.runs, "RUN-A", [unit("WU-1", "security_auditor", "completed_unaided")])
        rec = self.score()
        payload = json.dumps(rec)
        self.assertIn(bm.SCHEMA, payload)
        self.assertEqual(rec["schema"], bm.SCHEMA)
        self.assertIn("definitions", rec)
        self.assertIn("known_limits", rec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
