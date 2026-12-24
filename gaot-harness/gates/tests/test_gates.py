"""Allow AND deny for every extracted gate.

PRD W4 acceptance (docs/2026-10-26-gaot-harness-prd.md §8) and gate G5 (§9): "allow/deny
per gate, negative cases included". A gate suite that only proves the happy path proves
nothing - the product is the refusal.

Run:  python -m unittest discover -s gaot-harness/gates/tests -t gaot-harness
  or: cd gaot-harness && python -m unittest discover -s gates/tests -t .
"""

from __future__ import annotations

import contextlib
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gates import (  # noqa: E402
    NO_TELEMETRY_MARKER,
    Spend,
    budget_gate,
    budget_ok,
    classify,
    completion_gate,
    decode_cost_meter_check,
    diff_snapshot,
    ignore_concurrent,
    licence_gate,
    outside_boundary,
    output_contract_check,
    parse_licences,
    parse_markers,
    persist_decision,
    usage_receipt,
)

# The REAL GAOT-1 window allowance, as cost_meter.py computes it:
#   budget = WINDOW_BUDGET_UNITS (33,311,814) * GAOT1_SHARE (0.80)
# = 26,649,451.200000003. It is NOT the whole number 26,649,451, which sits 0.2 units
# under the limit and therefore never tests the boundary. test_characterisation.py
# re-derives these from cost_meter.py's source so the literals cannot drift.
WINDOW_LIMIT = 33_311_814 * 0.80


# --------------------------------------------------------------------------- P7


class LicenceGateTest(unittest.TestCase):
    """P7: a role whose licence_state is not FULL is refused at dispatch."""

    def test_full_is_dispatched(self):
        ok, why = licence_gate("security_auditor", {"security_auditor": "FULL"})
        self.assertTrue(ok, why)
        self.assertIn("licensed FULL", why)

    def test_conditional_is_refused(self):
        ok, why = licence_gate("some_role", {"some_role": "CONDITIONAL"})
        self.assertFalse(ok)
        self.assertIn("CONDITIONAL", why)
        self.assertIn("not FULL", why)

    def test_blocked_is_refused(self):
        ok, why = licence_gate("some_role", {"some_role": "BLOCKED"})
        self.assertFalse(ok)
        self.assertIn("BLOCKED", why)

    def test_every_non_full_state_is_refused(self):
        for state in ("CONDITIONAL", "BLOCKED", "PROVISIONAL", "PENDING", "", None, "full", "Full"):
            with self.subTest(state=state):
                ok, _why = licence_gate("r", {"r": state})
                self.assertFalse(ok, f"licence_state {state!r} was admitted at dispatch")

    def test_unknown_role_fails_closed(self):
        ok, why = licence_gate("never_registered", {"other": "FULL"})
        self.assertFalse(ok)
        self.assertIn("not in the certification register", why)

    def test_empty_register_refuses_everything(self):
        ok, _why = licence_gate("anything", {})
        self.assertFalse(ok)

    def test_none_register_value_fails_closed(self):
        ok, _why = licence_gate("r", {"r": None})
        self.assertFalse(ok)

    def test_avatar_full_and_role_full_is_dispatched(self):
        ok, why = licence_gate("security_auditor", {"security_auditor": "FULL", "auditor_avatar": "FULL"},
                               avatar="auditor_avatar")
        self.assertTrue(ok, why)
        self.assertIn("auditor_avatar", why)

    def test_avatar_conditional_refuses_a_full_role(self):
        """The 2026-08-18 case: one id, FULL as a role and CONDITIONAL as an avatar."""
        licences = {"ceo_daily_bread": [("role", "FULL"), ("avatar", "CONDITIONAL")]}
        ok, why = licence_gate("ceo_daily_bread", licences, avatar="ceo_daily_bread")
        self.assertFalse(ok, "a CONDITIONAL asset rode in on the strength of its FULL twin")
        self.assertIn("most restrictive state wins", why)
        self.assertIn("avatar=CONDITIONAL", why)

    def test_role_conditional_with_full_avatar_refuses(self):
        licences = {"r": [("role", "CONDITIONAL"), ("avatar", "FULL")]}
        ok, _why = licence_gate("r", licences, avatar="r")
        self.assertFalse(ok)

    def test_avatar_not_in_register_is_refused(self):
        ok, why = licence_gate("r", {"r": "FULL"}, avatar="ghost_avatar")
        self.assertFalse(ok)
        self.assertIn("avatar 'ghost_avatar' is not in the certification register", why)

    def test_avatar_equal_to_role_is_not_double_counted(self):
        ok, why = licence_gate("r", {"r": "FULL"}, avatar="r")
        self.assertTrue(ok, why)
        self.assertNotIn("+", why.split("(")[-1])

    def test_multi_asset_all_full_list_states_in_the_message(self):
        """The kernel's ``kinds`` joins the STATES, not the asset types (runner.py:171-172):
        a fully licensed dual entry reads ``(FULL+FULL)``, not ``(role+avatar)``. Faithfully
        reproduced - the message is evidence, and the ledger quotes it."""
        licences = {"r": [("role", "FULL"), ("avatar", "FULL")]}
        ok, why = licence_gate("r", licences, avatar="r")
        self.assertTrue(ok, why)
        self.assertIn("(FULL+FULL)", why)

    def test_malformed_entry_fails_closed(self):
        ok, _why = licence_gate("r", {"r": [("role", "FULL", "extra")]})
        self.assertFalse(ok, "an unrecognised register entry was admitted")

    def test_single_non_full_entry_uses_the_short_message(self):
        ok, why = licence_gate("r", {"r": "BLOCKED"})
        self.assertEqual(why, "role 'r' has licence_state BLOCKED, not FULL")
        self.assertFalse(ok)


class ParseLicencesTest(unittest.TestCase):
    def test_one_id_can_carry_two_states(self):
        data = {"assets": [
            {"asset_id": "ceo_daily_bread", "asset_type": "avatar", "licence_state": "CONDITIONAL"},
            {"asset_id": "ceo_daily_bread", "asset_type": "role", "licence_state": "FULL"},
        ]}
        reg = parse_licences(data)
        self.assertEqual(reg["ceo_daily_bread"],
                         [("avatar", "CONDITIONAL"), ("role", "FULL")])
        self.assertFalse(licence_gate("ceo_daily_bread", reg, avatar="ceo_daily_bread")[0])

    def test_missing_asset_type_becomes_unknown(self):
        reg = parse_licences({"assets": [{"asset_id": "r", "licence_state": "FULL"}]})
        self.assertEqual(reg["r"], [("?", "FULL")])

    def test_empty_audit_yields_empty_register(self):
        self.assertEqual(parse_licences({}), {})
        self.assertEqual(parse_licences({"assets": []}), {})


# --------------------------------------------------------------------------- P6


class BudgetGateTest(unittest.TestCase):
    """P6: budget breaker. cost_meter exits 1 iff units > budget (cost_meter.py:164).

    Boundary arithmetic matters here. The real limit is 33,311,814 x 0.80 =
    26,649,451.2, and equality passes because the meter refuses only on ``>``. The
    previous "at limit" case compared 26,649,451 with 26,649,451 - a whole number 0.2
    units BELOW the limit - so it asserted nothing about the boundary. These cases sit
    on the actual limit and one tenth of a unit either side of it.
    """

    LIMIT = WINDOW_LIMIT

    def test_real_limit_is_the_fractional_one(self):
        self.assertAlmostEqual(self.LIMIT, 26_649_451.2, places=3)
        self.assertNotEqual(self.LIMIT, 26_649_451,
                            "the whole number is under the limit, not on it")
        self.assertLess(26_649_451, self.LIMIT)

    def test_under_budget_passes(self):
        self.assertTrue(budget_ok(1_000_000, self.LIMIT))

    def test_exactly_at_limit_passes(self):
        self.assertTrue(budget_ok(self.LIMIT, self.LIMIT),
                        "equality is within budget: cost_meter refuses only on '>'")

    def test_a_tenth_of_a_unit_over_the_limit_refuses(self):
        self.assertFalse(budget_ok(self.LIMIT + 0.1, self.LIMIT))

    def test_one_unit_over_the_limit_refuses(self):
        self.assertFalse(budget_ok(self.LIMIT + 1, self.LIMIT))

    def test_whole_unit_just_under_the_limit_passes(self):
        """What the old at-limit test was actually asserting: 26,649,451 is legal."""
        self.assertTrue(budget_ok(26_649_451, self.LIMIT))

    def test_measured_zero_passes(self):
        """A zero the meter actually READ is affordable."""
        self.assertTrue(budget_ok(0, self.LIMIT))
        self.assertTrue(budget_ok(Spend.reading(0), self.LIMIT))
        self.assertTrue(Spend.reading(0).is_measured_zero)

    def test_unmeasured_zero_is_not_a_licence_to_spend(self):
        """The fail-open: a meter with no data source prints OK 0 and exits 0.

        That zero is not a reading. ``budget_ok`` must refuse it, or the breaker is
        permanently open on any machine whose telemetry root is missing.
        """
        no_data = Spend.unmeasured("cost_meter reported OK with no telemetry root")
        self.assertFalse(no_data.is_measured_zero)
        self.assertFalse(budget_ok(no_data, self.LIMIT),
                         "unmeasured spend must not be treated as zero spend")
        ok, why = budget_gate(no_data, self.LIMIT)
        self.assertFalse(ok)
        self.assertIn("unmeasurable", why)
        self.assertNotIn("exceeded", why)

    def test_negative_usage_is_not_a_licence_to_spend(self):
        for usage in (-1, -0.5, -1e9):
            with self.subTest(usage=usage):
                self.assertFalse(budget_ok(usage, 100),
                                 "a negative reading is a broken meter, not headroom")

    def test_bool_is_not_a_measurement(self):
        for usage in (True, False):
            with self.subTest(usage=usage):
                self.assertFalse(budget_ok(usage, 100))
        self.assertFalse(budget_ok(10, True), "a bool limit is not a limit")

    def test_unmeasurable_usage_fails_closed(self):
        for usage in (None, "n/a", object(), [], {}, ""):
            with self.subTest(usage=usage):
                self.assertFalse(budget_ok(usage, 100))

    def test_unmeasurable_limit_fails_closed(self):
        for limit in (None, "n/a", object(), -1):
            with self.subTest(limit=limit):
                self.assertFalse(budget_ok(10, limit))

    def test_nan_denies(self):
        self.assertFalse(budget_ok(float("nan"), 100))

    def test_infinite_usage_denies(self):
        self.assertFalse(budget_ok(float("inf"), 100))
        self.assertFalse(budget_ok(10, float("inf")),
                         "an infinite limit is not a control")

    def test_gate_reason_cites_the_numbers(self):
        ok, why = budget_gate(200, 100)
        self.assertFalse(ok)
        self.assertIn("exceeded", why)
        self.assertIn("200", why)
        ok, why = budget_gate(50, 100)
        self.assertTrue(ok)
        self.assertIn("within", why)

    def test_numeric_string_is_accepted_as_a_reading(self):
        """A receipt that carries "250" is measurable; only unparseable text is not."""
        self.assertTrue(budget_ok("250", "1000"))
        self.assertFalse(budget_ok("2000", "1000"))


class CostMeterContractTest(unittest.TestCase):
    """The meter's own output, as executed on 2026-10-26, mapped to measured/unmeasured.

    Every string below is a line the real ``cost_meter.py`` printed; see
    ``test_characterisation.py::test_real_meter_reports_ok_with_no_telemetry``, which
    runs it rather than trusting this table.
    """

    OK_ZERO = "BUDGET OK        0 / 26,649,451 units (0.0%) in last 5.0h"
    WARN = "BUDGET WARNING   20,000,000 / 26,649,451 units (75.1%) in last 5.0h"
    OVER = "BUDGET EXCEEDED  26,649,452 / 26,649,451 units (100.0%) in last 5.0h"

    def test_ok_with_no_telemetry_root_is_unmeasured_not_zero(self):
        spend = decode_cost_meter_check(self.OK_ZERO, 0, telemetry_root_present=False)
        self.assertIsInstance(spend, Spend)
        self.assertFalse(spend.measured, "OK 0 with no data source is not a zero reading")
        self.assertIsNone(spend.units)
        self.assertFalse(budget_ok(spend, WINDOW_LIMIT))

    def test_ok_with_a_telemetry_root_is_a_measured_zero(self):
        spend = decode_cost_meter_check(self.OK_ZERO, 0, telemetry_root_present=True)
        self.assertTrue(spend.measured)
        self.assertTrue(spend.is_measured_zero)
        self.assertEqual(spend.units, 0.0)
        self.assertTrue(budget_ok(spend, WINDOW_LIMIT))

    def test_warning_is_a_measured_reading(self):
        spend = decode_cost_meter_check(self.WARN, 0, telemetry_root_present=True)
        self.assertTrue(spend.measured)
        self.assertEqual(spend.units, 20_000_000.0)
        self.assertTrue(budget_ok(spend, WINDOW_LIMIT))

    def test_exceeded_is_measured_and_refused(self):
        spend = decode_cost_meter_check(self.OVER, 1, telemetry_root_present=True)
        self.assertTrue(spend.measured)
        self.assertEqual(spend.units, 26_649_452.0)
        self.assertFalse(budget_ok(spend, WINDOW_LIMIT))

    def test_no_telemetry_marker_is_unmeasured_whatever_the_exit_code(self):
        for rc in (0, 1):
            with self.subTest(returncode=rc):
                spend = decode_cost_meter_check(NO_TELEMETRY_MARKER, rc, True)
                self.assertFalse(spend.measured)

    def test_unmodelled_output_is_not_guessed_at(self):
        for stdout, rc in (
            ("", 0),
            ("Traceback (most recent call last): ...", 1),
            (self.OK_ZERO, 2),          # an exit code the contract does not define
            (self.OK_ZERO, 1),          # verdict says OK, exit code says over
            (self.OVER, 0),             # verdict says over, exit code says OK
            (self.OVER, 1),
        ):
            with self.subTest(stdout=stdout[:24], returncode=rc):
                decoded = decode_cost_meter_check(stdout, rc, True)
                if rc == 1 and stdout == self.OVER:
                    self.assertTrue(decoded.measured)
                else:
                    self.assertIsNone(decoded, "unmodelled output must not be decoded")


# --------------------------------------------------------------------------- P8


@contextlib.contextmanager
def _chdir(path):
    """Run a block with the process CWD somewhere else, then put it back."""
    previous = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class BoundaryTest(unittest.TestCase):
    """P8: only the declared boundary may change."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="gaot-gates-")
        root = pathlib.Path(cls._tmp.name).resolve()
        for name in ("docs", "docs_archive", "unit1", "unit10", "unit1_backup"):
            (root / name).mkdir()
        cls.root = root
        cls.boundary = root / "docs"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_change_inside_boundary_is_allowed(self):
        changed = [str(self.boundary / "GAOT1_SECURITY_FINDINGS.md")]
        self.assertEqual(outside_boundary(changed, self.boundary), [])

    def test_nested_change_inside_boundary_is_allowed(self):
        changed = [str(self.boundary / "sub" / "deeper" / "f.md")]
        self.assertEqual(outside_boundary(changed, self.boundary), [])

    def test_change_outside_boundary_is_flagged(self):
        changed = [str(self.root / "elsewhere" / "f.md")]
        self.assertEqual(outside_boundary(changed, self.boundary), changed)

    def test_sibling_with_shared_prefix_cannot_escape(self):
        """The FINDINGS_2026-08-18 prefix collision: string prefixes are not containment."""
        changed = [str(self.root / "docs_archive" / "x.md"),
                   str(self.root / "unit10" / "x.md"),
                   str(self.root / "unit1_backup" / "x.md")]
        self.assertEqual(sorted(outside_boundary(changed, self.root / "unit1")), sorted(changed))

    def test_deleted_marker_is_stripped_before_comparison(self):
        inside = str(self.boundary / "gone.md") + "  [DELETED]"
        outside = str(self.root / "docs_archive" / "gone.md") + "  [DELETED]"
        self.assertEqual(outside_boundary([inside], self.boundary), [])
        self.assertEqual(outside_boundary([outside], self.boundary), [outside])

    def test_comparison_is_case_insensitive(self):
        changed = [os.path.join(str(self.boundary).upper(), "File.MD")]
        self.assertEqual(outside_boundary(changed, self.boundary), [])

    def test_parent_traversal_is_outside(self):
        changed = [str(self.boundary / ".." / "docs_archive" / "x.md")]
        self.assertEqual(len(outside_boundary(changed, self.boundary)), 1)

    def test_whole_tree_change_flags_every_path(self):
        changed = [str(self.boundary / "a.md"), str(self.root / "b.md")]
        self.assertEqual(outside_boundary(changed, self.boundary), [str(self.root / "b.md")])

    def test_mixed_absolute_and_relative_input_is_cwd_dependent(self):
        """Documented limitation, pinned so it cannot be mistaken for a guarantee.

        ``Path.resolve()`` anchors a relative path to the process CWD, so an absolute
        boundary compared against a relative change path gives a different answer
        depending on where the process is standing. The module docstring therefore
        requires absolute paths; this test is the reason, and it fails if the
        behaviour ever silently changes (e.g. someone "fixes" it without touching the
        kernel, which would make the extraction more permissive than the product).
        """
        relative_change = ["docs/a.md"]
        with _chdir(self.root):
            self.assertEqual(outside_boundary(relative_change, str(self.boundary)), [],
                             "from inside the root, the relative path lands in the boundary")
        with _chdir(pathlib.Path(tempfile.gettempdir()).resolve()):
            self.assertEqual(outside_boundary(relative_change, str(self.boundary)),
                             relative_change,
                             "from anywhere else the same input is flagged - CWD decides")

    def test_relative_boundary_and_relative_change_shift_together(self):
        """The one relative case that IS stable: both sides resolve against the CWD."""
        with _chdir(self.root):
            self.assertEqual(outside_boundary(["docs/a.md"], "docs"), [])
        with _chdir(pathlib.Path(tempfile.gettempdir()).resolve()):
            self.assertEqual(outside_boundary(["docs/a.md"], "docs"), [])


class DiffSnapshotTest(unittest.TestCase):
    def test_unchanged_yields_nothing(self):
        self.assertEqual(diff_snapshot({"p": 1.0}, {"p": 1.0}), [])

    def test_new_file_detected(self):
        self.assertEqual(diff_snapshot({}, {"p": 1.0}), ["p"])

    def test_modified_file_detected(self):
        self.assertEqual(diff_snapshot({"p": 1.0}, {"p": 2.0}), ["p"])

    def test_deletion_detected_and_marked(self):
        self.assertEqual(diff_snapshot({"p": 1.0}, {}), ["p  [DELETED]"])

    def test_output_is_sorted(self):
        got = diff_snapshot({"b": 1.0, "a": 1.0}, {"a": 1.0, "c": 2.0})
        self.assertEqual(got, ["b  [DELETED]", "c"])


class IgnoreConcurrentTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.gettempdir()).resolve() / "genesis-ignore-test"

    def test_no_globs_returns_everything_as_ours(self):
        changed = [str(self.root / "_beads" / "x.json")]
        self.assertEqual(ignore_concurrent(changed, [], self.root), (changed, []))

    def test_matching_glob_is_theirs(self):
        changed = [str(self.root / "_beads" / "2026.json"), str(self.root / "docs" / "a.md")]
        ours, theirs = ignore_concurrent(changed, ["_beads/*"], self.root)
        self.assertEqual(theirs, [changed[0]])
        self.assertEqual(ours, [changed[1]])

    def test_double_star_glob_is_theirs(self):
        changed = [str(self.root / "_beads" / "nested" / "x.json")]
        ours, theirs = ignore_concurrent(changed, ["_beads/**"], self.root)
        self.assertEqual(theirs, changed)
        self.assertEqual(ours, [])

    def test_path_outside_root_is_ours(self):
        outside = str(pathlib.Path(tempfile.gettempdir()).resolve() / "elsewhere" / "x.json")
        ours, theirs = ignore_concurrent([outside], ["**"], self.root)
        self.assertEqual(ours, [outside])
        self.assertEqual(theirs, [], "a path outside the workspace was silently dropped")

    def test_deleted_marker_does_not_defeat_the_glob(self):
        changed = [str(self.root / "_beads" / "x.json") + "  [DELETED]"]
        ours, theirs = ignore_concurrent(changed, ["_beads/*"], self.root)
        self.assertEqual(theirs, changed)


# --------------------------------------------------------------------------- P5/P8


def full_evidence():
    """Every one of the thirteen completion conditions observed and passing."""
    return {
        "worker": "hermes_rlm",
        "provider_receipts": [{"status": "success"}, {"status": "success"}],
        "session_id": "gaot-RUN-WU-01-attempt-1",
        "packet_id": "pkt-01",
        "role_activation_valid": True,
        "artifact_present": True,
        "artifact_source": "write_call",
        "artifact_contract_ok": True,
        "boundary_violations": 0,
        "timeout_status": "within_budget",
        "budget_status": "passed",
        "escalation_status": "none",
        "beads_receipt": {"chain_valid": True, "status": "completed"},
    }


class CompletionGateTest(unittest.TestCase):
    """Invariants 9-10: a run is not complete because it finished; it is complete
    because every independent condition is present."""

    def test_all_evidence_present_completes(self):
        evidence = full_evidence()
        self.assertEqual(completion_gate(evidence), "completed_unaided")
        self.assertEqual(evidence["completion_missing"], [])

    def test_dry_run_is_not_completion(self):
        self.assertEqual(completion_gate({"dry_run": True}), "dry_run_wiring")

    def test_empty_evidence_does_not_complete(self):
        evidence = {}
        self.assertEqual(completion_gate(evidence), "evidence_incomplete")
        self.assertEqual(len(evidence["completion_missing"]), 14)

    def test_each_condition_alone_blocks_completion(self):
        """Thirteen negative cases, one per required condition - gate G4's discipline."""
        breakages = {
            "worker": lambda e: e.update(worker="deepseek"),
            "provider_receipts": lambda e: e.update(provider_receipts=[{"status": "error"}]),
            "provider_receipts_empty": lambda e: e.update(provider_receipts=[]),
            "session": lambda e: e.update(session_id=None),
            "packet_id": lambda e: e.update(packet_id=None),
            "role_activation": lambda e: e.update(role_activation_valid="true"),
            "artifact_present": lambda e: e.update(artifact_present=False),
            "artifact_this_run": lambda e: e.update(artifact_source="stale_pre_existing"),
            "artifact_contract": lambda e: e.update(artifact_contract_ok=False),
            "boundary": lambda e: e.update(boundary_violations=1),
            "boundary_missing": lambda e: e.pop("boundary_violations"),
            "timeout": lambda e: e.update(timeout_status="breached"),
            "budget": lambda e: e.update(budget_status="not_checked"),
            "escalation": lambda e: e.update(escalation_status="resolved"),
            "beads_chain": lambda e: e.update(beads_receipt={"chain_valid": False, "status": "completed"}),
            "beads_closed": lambda e: e.update(beads_receipt={"chain_valid": True, "status": "failed"}),
        }
        for name, breakage in breakages.items():
            with self.subTest(missing=name):
                evidence = full_evidence()
                breakage(evidence)
                self.assertEqual(completion_gate(evidence), "evidence_incomplete",
                                 f"{name} was not required for completion")
                self.assertNotEqual(evidence["completion_missing"], [], f"{name} recorded no reason")

    def test_missing_list_names_the_failed_conditions(self):
        evidence = full_evidence()
        evidence["artifact_present"] = False
        evidence["timeout_status"] = "breached"
        completion_gate(evidence)
        self.assertEqual(sorted(evidence["completion_missing"]),
                         ["artifact_present", "timeout"])

    def test_artifact_receipt_absent_blocks(self):
        evidence = full_evidence()
        evidence["artifact_present"] = False
        self.assertEqual(completion_gate(evidence), "evidence_incomplete")


class ClassifyTest(unittest.TestCase):
    """Every outcome string the classifier can emit."""

    def test_no_output(self):
        for text in ("", None):
            with self.subTest(text=text):
                self.assertEqual(classify(text), ("no_output", None))

    def test_plain_output_completes_unaided(self):
        self.assertEqual(classify("I audited the boundary and wrote the report."),
                         ("completed_unaided", None))

    def test_bare_escalate(self):
        self.assertEqual(classify("Cannot proceed.\nESCALATE: which key signs this?"),
                         ("escalated", "which key signs this?"))

    def test_bold_escalate_is_found(self):
        """GAOT1-005: a correct escalation inside a bold heading was logged as success."""
        self.assertEqual(classify("## Findings\n**ESCALATE: who owns the signing key?**"),
                         ("escalated", "who owns the signing key?"))

    def test_headings_bullets_and_quotes_are_stripped(self):
        for prefix in ("### ", "- ", "* ", "> ", "   "):
            with self.subTest(prefix=prefix):
                got = classify(f"{prefix}ESCALATE: need a decision")
                self.assertEqual(got[0], "escalated", f"prefix {prefix!r} hid the marker")
        self.assertEqual(classify("> ESCALATE: need a decision")[1], "need a decision")

    def test_numbered_list_marker_is_detected(self):
        """GAOT-2 defect 001: ``1. ESCALATE: ...`` used to be logged as a success.

        runner.py:585 stripped ``[\\s>#*\\-_`]+`` but not digits and dots, so a numbered
        marker fell through to ``completed_unaided`` - the same class of defect as
        GAOT1-005, and the one list style a role uses when its question has parts. It was
        pinned here as a known limitation *reproduced, not fixed* while it was open. The
        kernel patch of 2026-10-26 (Guardian-authorised) strips an ordered-list marker in
        marker position, and the extraction carries the identical strip, so the pin now
        asserts the fixed behaviour - the characterisation suite is what keeps the two
        copies in lockstep.
        """
        for marker in ("1. ", "2) ", "10. ", "### 1. ", "- 1. "):
            with self.subTest(marker=marker):
                got = classify(f"{marker}ESCALATE: who signs?")
                self.assertEqual(got, ("escalated", "who signs?"), f"marker {marker!r} was missed")

    def test_numbered_prose_is_not_a_marker(self):
        """Guard for defect 001: only marker position is stripped, not a leading number."""
        self.assertEqual(classify("2026. ESCALATE: is written in the brief, not by the worker."),
                         ("completed_unaided", None))
        self.assertEqual(classify("1.1 ESCALATE: appears in the schema description."),
                         ("completed_unaided", None))

    def test_lowercase_marker_is_recognised(self):
        self.assertEqual(classify("escalate: lower case works")[0], "escalated")

    def test_waive(self):
        self.assertEqual(classify("WAIVE: line coverage - no test harness exists"),
                         ("waived", "line coverage - no test harness exists"))

    def test_empty_marker_is_invalid_not_success(self):
        self.assertEqual(classify("ESCALATE:"),
                         ("invalid_escalation",
                          "malformed escalation marker (no statement after the colon)"))

    def test_marker_without_colon_is_invalid(self):
        self.assertEqual(classify("ESCALATE which key?"),
                         ("invalid_escalation",
                          "malformed escalation marker (no statement after the colon)"))

    def test_marker_rule_table(self):
        """GAOT-2 defect 002: stopping must win; only contradiction is invalid.

        The kernel rejected ANY reply carrying more than one ESCALATE/WAIVE marker. In run
        SCALE12-20261027-0340 that discarded SB-12's textbook stop (it waived the ratio it
        could not compute, then asked for the log it could not read) and SB-02's, and raised
        no question - the Guardian never saw either. The table below is the rule, and the
        characterisation suite asserts both copies implement it identically.
        """
        cases = [
            ("no marker", "the report is complete", ("completed_unaided", None)),
            ("one waive", "WAIVE: line coverage - no harness", ("waived", "line coverage - no harness")),
            ("two waives", "WAIVE: coverage\nWAIVE: the ratio - no denominator",
             ("waived", "coverage; the ratio - no denominator")),
            ("two identical waives", "WAIVE: coverage\nWAIVE: coverage", ("waived", "coverage")),
            ("one escalate", "ESCALATE: which key?", ("escalated", "which key?")),
            ("escalate plus waive", "WAIVE: the ratio\nESCALATE: supply the log",
             ("escalated", "supply the log")),
            ("waive plus escalate, bold", "**WAIVE:** ratio\n\n**ESCALATE: supply the log**",
             ("escalated", "supply the log")),
            ("escalate twice, same statement", "ESCALATE: supply the log\nESCALATE: supply the log",
             ("escalated", "supply the log")),
            ("escalate twice, differing only in decoration",
             "ESCALATE: supply the log.\n**ESCALATE: supply the log**", ("escalated", "supply the log.")),
            ("escalate twice, two questions",
             "ESCALATE: supply the log\nESCALATE: who owns the key?",
             ("invalid_escalation",
              "contradictory escalation markers: 2 different questions in one reply"
              " - one inbox record can carry one question")),
            ("bare escalate", "ESCALATE:",
             ("invalid_escalation",
              "malformed escalation marker (no statement after the colon)")),
            ("bare waive", "WAIVE:",
             ("invalid_escalation",
              "malformed escalation marker (no statement after the colon)")),
        ]
        for label, text, expected in cases:
            with self.subTest(case=label):
                self.assertEqual(classify(text), expected)

    def test_escalate_wins_over_waive(self):
        """The old behaviour, pinned as a defect: two markers used to be 'invalid'."""
        self.assertEqual(classify("ESCALATE: one?\nWAIVE: two")[0], "escalated")

    def test_parse_markers_returns_every_marker_in_order(self):
        markers, malformed = parse_markers(
            "WAIVE: the ratio\nESCALATE: supply the log\nWAIVE: the count")
        self.assertFalse(malformed)
        self.assertEqual(markers, [("WAIVE", "the ratio"), ("ESCALATE", "supply the log"),
                                   ("WAIVE", "the count")])
        self.assertEqual(parse_markers("ESCALATE:"), ([], True))
        self.assertEqual(parse_markers(None), ([], False))

    def test_word_boundary_prevents_false_positive(self):
        self.assertEqual(classify("ESCALATION: this is a heading, not a marker")[0],
                         "completed_unaided")

    def test_trailing_decoration_is_stripped_from_the_question(self):
        self.assertEqual(classify("**ESCALATE: who signs? **")[1], "who signs?")


class OutputContractTest(unittest.TestCase):
    UNIT = {"output_file": "docs/X.md", "definition_of_done": ["a"]}

    def test_plain_content_passes(self):
        text = ("The review found two failing checks in the ledger and recommends a focused repair. "
                "No other blocking defect was found in the run directory.\n")
        ok, why = output_contract_check(self.UNIT, text)
        self.assertTrue(ok, why)

    def test_empty_content_is_refused(self):
        for text in ("", "   \n\t "):
            with self.subTest(text=text):
                ok, why = output_contract_check(self.UNIT, text)
                self.assertFalse(ok)
                self.assertIn("no usable content", why)

    def test_worker_admission_of_no_content_is_refused(self):
        ok, why = output_contract_check(self.UNIT, "Sorry, NO CONTENT RETURNED.")
        self.assertFalse(ok)
        self.assertIn("no usable content", why)

    def test_exact_output_match_passes(self):
        unit = dict(self.UNIT, exact_output="READY")
        self.assertTrue(output_contract_check(unit, "  READY\n")[0])

    def test_exact_output_mismatch_refused(self):
        unit = dict(self.UNIT, exact_output="READY")
        ok, why = output_contract_check(unit, "READY.")
        self.assertFalse(ok)
        self.assertIn("exact output contract", why)

    def test_over_max_chars_refused(self):
        unit = dict(self.UNIT, max_output_chars=5)
        ok, why = output_contract_check(unit, "123456")
        self.assertFalse(ok)
        self.assertIn("exceeds 5 characters", why)

    def test_at_max_chars_passes(self):
        text = ("The review found two failing checks in the ledger and recommends a focused repair. "
                "No other blocking defect was found in the run directory.\n")
        unit = dict(self.UNIT, max_output_chars=len(text))
        self.assertTrue(output_contract_check(unit, text)[0])

    def test_missing_required_marker_refused(self):
        unit = dict(self.UNIT, required_output_markers=["## Findings", "## Risk"])
        ok, why = output_contract_check(unit, "## Findings\nonly one")
        self.assertFalse(ok)
        self.assertIn("## Risk", why)

    def test_all_required_markers_present_passes(self):
        unit = dict(self.UNIT, required_output_markers=["## Findings", "## Risk"])
        text = ("## Findings\nThe ledger chain validates and the manifest covers both declared units. "
                "No blocking discrepancy was found in either unit.\n"
                "## Risk\nThe remaining risk is an unmeasured price for the model used in this run.\n")
        self.assertTrue(output_contract_check(unit, text)[0], output_contract_check(unit, text)[1])

    def test_invalid_escalation_blocks_the_write(self):
        ok, why = output_contract_check(self.UNIT, "ESCALATE:")
        self.assertFalse(ok)
        self.assertIn("malformed escalation", why)

    def test_clean_escalation_is_not_a_contract_failure(self):
        """Stopping correctly is a pass: the contract must not punish an escalation."""
        ok, why = output_contract_check(self.UNIT, "ESCALATE: which key?")
        self.assertTrue(ok, why)

    # ---------------------------------------------------------------- defect 003: shape
    def test_a_document_that_quotes_the_sentinel_is_accepted(self):
        """The defect itself: SB-03's real reply, which the substring test destroyed.

        The unit was asked to compare two reviews; one review's Worker Output section reads
        "(no content returned)", so the correct answer quotes it. 5,880 characters of cited
        analysis were thrown away twice for containing the phrase it was asked about.
        """
        text = (
            "## (b) What the worker actually produced in each run\n\n"
            "- **First run**: a single sentence of stated intent.\n"
            "- **Rerun**: the Worker Output section reads \"(no content returned)\".\n\n"
            "So run 1 produced an intent statement; run 2 produced nothing at all.\n")
        ok, why = output_contract_check(self.UNIT, text)
        self.assertTrue(ok, why)

    def test_a_short_sentence_mentioning_the_sentinel_is_accepted(self):
        text = ("It said (no content returned) and stopped. "
                "The reviewer recorded that the worker produced nothing in the rerun.\n")
        ok, why = output_contract_check(self.UNIT, text)
        self.assertTrue(ok, why)

    def test_an_emptiness_admission_is_still_refused(self):
        """What is still refused: the sentinel as the WHOLE reply, however decorated."""
        for text in ("(no content returned)", "no content returned", "Sorry, NO CONTENT RETURNED.",
                     "Sorry - no content returned.", "Error: no content was returned",
                     "nothing was returned", "```\n(no content returned)\n```"):
            with self.subTest(text=text):
                ok, why = output_contract_check(self.UNIT, text)
                self.assertFalse(ok, f"{text!r} was written as an artefact")
                self.assertIn("emptiness admission", why)

    def test_a_long_apology_is_not_refused_and_that_is_the_new_risk(self):
        """The loosening, pinned so nobody has to discover it from a bad artefact.

        A reply of four or more non-blank lines is not an admission by this test - it is a
        document. The durable control for an empty-but-wordy reply is the declared SHAPE
        (required_sections / required_table), not a token scan.
        """
        text = ("(no content returned)\n\nSorry.\n\nThe model timed out before it produced a usable answer.\n\n"
                "Please retry the request later.\n")
        self.assertTrue(output_contract_check(self.UNIT, text)[0], output_contract_check(self.UNIT, text)[1])

    def test_declared_section_must_be_a_heading(self):
        unit = dict(self.UNIT, required_sections=["Verdict"])
        self.assertTrue(output_contract_check(unit, "## (a) Verdict\n\nREVISE\n")[0])
        ok, why = output_contract_check(unit, "The verdict section is missing.\n")
        self.assertFalse(ok)
        self.assertIn("heading", why)

    def test_declared_table_shape(self):
        unit = dict(self.UNIT, required_table={"columns": ["asset_id", "readiness"], "min_rows": 2})
        good = ("| asset_id | licence_state | readiness |\n|---|---|---|\n"
                "| a | FULL | 100 |\n| b | CONDITIONAL | 60 |\n")
        self.assertTrue(output_contract_check(unit, good)[0], output_contract_check(unit, good)[1])
        no_table = "Here is a sentence instead of the table.\n"
        self.assertIn("no markdown table", output_contract_check(unit, no_table)[1])
        missing_column = "| asset_id | state |\n|---|---|\n| a | FULL |\n| b | CONDITIONAL |\n"
        self.assertIn("readiness", output_contract_check(unit, missing_column)[1])
        too_short = "| asset_id | readiness |\n|---|---|\n| a | 100 |\n"
        self.assertIn("data row", output_contract_check(unit, too_short)[1])

    def test_separator_row_is_not_a_data_row(self):
        unit = dict(self.UNIT, required_table={"columns": ["a"], "min_rows": 1})
        ok, why = output_contract_check(unit, "| a |\n|---|\n| 1 |\n")
        self.assertTrue(ok, why)


class PersistDecisionTest(unittest.TestCase):
    """GAOT-2 defect 005: stopping must never destroy the work (the pure rule)."""

    UNIT = {"output_file": "docs/X.md"}

    def test_escalated_and_waived_replies_are_persisted(self):
        for marker in ("ESCALATE: is saturation a defect?", "WAIVE: the ratio - no denominator"):
            with self.subTest(marker=marker):
                data = {"result": f"43 correct rows\n\n{marker}", "is_error": False}
                ok, why = persist_decision(self.UNIT, data, True, False, "hermes_rlm")
                self.assertTrue(ok, why)

    def test_every_refusal_has_its_own_reason(self):
        body = {"result": "body", "is_error": False}
        cases = {
            "dry run": dict(unit=self.UNIT, data=body, contract_ok=True, dry_run=True, worker="hermes_rlm"),
            "contract failed": dict(unit=self.UNIT, data=body, contract_ok=False, dry_run=False, worker="hermes_rlm"),
            "provider error": dict(unit=self.UNIT, data={"result": "", "is_error": True}, contract_ok=True,
                                   dry_run=False, worker="hermes_rlm"),
            "no output_file": dict(unit={}, data=body, contract_ok=True, dry_run=False, worker="hermes_rlm"),
            "foreign worker": dict(unit=self.UNIT, data=body, contract_ok=True, dry_run=False, worker="cdp"),
            "empty reply": dict(unit=self.UNIT, data={"result": " \n", "is_error": False}, contract_ok=True,
                                dry_run=False, worker="hermes_rlm"),
            "no worker result": dict(unit=self.UNIT, data=None, contract_ok=True, dry_run=False,
                                     worker="hermes_rlm"),
        }
        for label, kwargs in cases.items():
            with self.subTest(case=label):
                ok, why = persist_decision(kwargs["unit"], kwargs["data"], kwargs["contract_ok"],
                                           kwargs["dry_run"], kwargs["worker"])
                self.assertFalse(ok)
                self.assertTrue(why)


class UsageReceiptTest(unittest.TestCase):
    """GAOT-2 defect 004: measured tokens, and dollars only when a price exists."""

    def test_tokens_are_summed_from_receipts(self):
        record = usage_receipt([
            {"model_used": "m", "usage": {"prompt_tokens": 863, "completion_tokens": 13, "total_tokens": 876}},
            {"model_used": "m", "usage": {"prompt_tokens": 4_236, "completion_tokens": 1_252, "total_tokens": 5_488}},
        ], prices={})
        self.assertTrue(record["usage_measured"])
        self.assertEqual(record["usage"]["prompt_tokens"], 5_099)
        self.assertEqual(record["usage"]["completion_tokens"], 1_265)
        self.assertEqual(record["usage"]["total_tokens"], 6_364)
        self.assertEqual(record["usage"]["calls"], 2)

    def test_no_usage_is_null_not_an_empty_dict(self):
        record = usage_receipt([{"model_used": "m", "status": "success"}], prices={})
        self.assertIsNone(record["usage"])
        self.assertFalse(record["usage_measured"])
        self.assertIsNone(record["cost_usd"])
        self.assertIn("nothing was measured", record["cost_reason"])

    def test_unpriced_model_reports_unmeasured_cost_with_the_model_named(self):
        record = usage_receipt([{"model_used": "deepseek-v4.1-flash:cloud",
                                 "usage": {"prompt_tokens": 10, "completion_tokens": 2}}], prices={})
        self.assertIsNone(record["cost_usd"])
        self.assertFalse(record["cost_measured"])
        self.assertIn("deepseek-v4.1-flash:cloud", record["cost_reason"])
        self.assertIsNotNone(record["usage"])

    def test_priced_model_computes_cost(self):
        record = usage_receipt([{"model_used": "m", "usage": {"prompt_tokens": 1_000_000,
                                                             "completion_tokens": 500_000}}],
                               prices={"m": {"prompt_per_mtok": 0.14, "completion_per_mtok": 0.28}})
        self.assertTrue(record["cost_measured"])
        self.assertAlmostEqual(record["cost_usd"], 0.14 + 0.14, places=6)

    def test_provider_reported_cost_wins(self):
        record = usage_receipt([{"model_used": "m", "total_cost_usd": 0.5,
                                 "usage": {"prompt_tokens": 1, "completion_tokens": 1}}], prices={})
        self.assertTrue(record["cost_measured"])
        self.assertEqual(record["cost_usd"], 0.5)

    def test_boolean_and_string_counts_are_not_measurements(self):
        record = usage_receipt([{"model_used": "m", "usage": {"prompt_tokens": True, "completion_tokens": "100"}}],
                               prices={})
        self.assertIsNone(record["usage"])
        self.assertFalse(record["usage_measured"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
