"""Characterisation suite: the extracted gates must behave EXACTLY like the kernel.

This is the test that matters. The others prove the copy is sane; this one proves it is
the same control. ``_warehouse/tools/gaot1/runner.py`` is the proven production kernel and
is never edited by this workstream, so the only honest way to know the extraction did not
quietly weaken a gate is to import the kernel and call BOTH implementations with the same
input, then compare the full return value - message strings included.

Where a divergence is unavoidable it is asserted explicitly, so it is a recorded fact
with a test attached rather than a silence:

  1. ``budget_ok``      kernel takes ``log`` and shells out to cost_meter; the pure form
                        takes ``(usage, window_limit)``. The kernel's decision -
                        ``cost_meter.returncode == 0`` - is compared against the pure
                        predicate, with the cost_meter contract reproduced in a stub.
  2. ``ignore_concurrent``  kernel reads module-global ``GENESIS_ROOT``; the pure form
                        takes the root as a parameter. Called with the kernel's own
                        ``GENESIS_ROOT``, outputs must be identical.
  3. ``load_licences``  the audit subprocess and its ``SystemExit`` stay in the kernel;
                        only the parse is extracted, as ``parse_licences``.

Run:  cd gaot-harness && python -m unittest discover -s gates/tests -t . -v
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve()
HARNESS = HERE.parents[2]                      # .../gaot-harness
REPO = HARNESS.parent                          # .../genesis_holdings
KERNEL_PATH = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"
COST_METER_PATH = REPO / "_warehouse" / "tools" / "cost_meter" / "cost_meter.py"

# The real GAOT-1 window allowance: WINDOW_BUDGET_UNITS (33,311,814) * GAOT1_SHARE
# (0.80) = 26,649,451.2. Fractional on purpose - see the at-limit case below.
REAL_LIMIT = 33_311_814 * 0.80

sys.path.insert(0, str(HARNESS))

import gates as G  # noqa: E402


def load_kernel():
    """Import runner.py as a module, without executing its __main__ block."""
    if not KERNEL_PATH.is_file():
        raise RuntimeError(f"kernel not found at {KERNEL_PATH}; this suite cannot characterise nothing")
    spec = importlib.util.spec_from_file_location("gaot1_kernel", KERNEL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


K = load_kernel()


def observe(fn):
    """Return the outcome in a comparable form: the value, or the exception it raised.

    Exceptions are compared too. An extraction that raises where the kernel returns (or
    returns where the kernel raises) has changed the control, and that is a finding.
    """
    try:
        return ("return", fn())
    except Exception as exc:  # noqa: BLE001 - the exception IS the observation
        return ("raise", type(exc).__name__, str(exc))


class Characterised(unittest.TestCase):
    """Shared comparison driver. Subclasses supply case tables."""

    def assert_same(self, label, kernel_call, extracted_call):
        kernel_observed = observe(kernel_call)
        extracted_observed = observe(extracted_call)
        self.assertEqual(
            extracted_observed, kernel_observed,
            f"\nDIVERGENCE at case {label!r}"
            f"\n  kernel   : {kernel_observed}"
            f"\n  extracted: {extracted_observed}",
        )
        return kernel_observed

    def run_cases(self, cases):
        for label, kernel_call, extracted_call in cases:
            with self.subTest(case=label):
                self.assert_same(label, kernel_call, extracted_call)
        self.assertGreater(len(cases), 0)


def pair(label, fn):
    """One case body, called against both modules."""
    return (label, lambda: fn(K), lambda: fn(G))


# --------------------------------------------------------------------------- P7

LICENCE_CASES = [
    pair("full via str shape", lambda m: m.licence_gate("r", {"r": "FULL"})),
    pair("conditional refused", lambda m: m.licence_gate("r", {"r": "CONDITIONAL"})),
    pair("blocked refused", lambda m: m.licence_gate("r", {"r": "BLOCKED"})),
    pair("lowercase not full", lambda m: m.licence_gate("r", {"r": "full"})),
    pair("empty state", lambda m: m.licence_gate("r", {"r": ""})),
    pair("none state", lambda m: m.licence_gate("r", {"r": None})),
    pair("unknown role", lambda m: m.licence_gate("nobody", {"r": "FULL"})),
    pair("empty register", lambda m: m.licence_gate("r", {})),
    pair("avatar equal to role", lambda m: m.licence_gate("r", {"r": "FULL"}, avatar="r")),
    pair("avatar full", lambda m: m.licence_gate("r", {"r": "FULL", "a": "FULL"}, avatar="a")),
    pair("avatar conditional", lambda m: m.licence_gate("r", {"r": "FULL", "a": "CONDITIONAL"}, avatar="a")),
    pair("avatar blocked", lambda m: m.licence_gate("r", {"r": "FULL", "a": "BLOCKED"}, avatar="a")),
    pair("avatar unknown", lambda m: m.licence_gate("r", {"r": "FULL"}, avatar="ghost")),
    pair("avatar none explicitly", lambda m: m.licence_gate("r", {"r": "FULL"}, avatar=None)),
    pair("dual entries full", lambda m: m.licence_gate("r", {"r": [("role", "FULL"), ("avatar", "FULL")]}, avatar="r")),
    pair("dual entries role full avatar cond",
         lambda m: m.licence_gate("r", {"r": [("role", "FULL"), ("avatar", "CONDITIONAL")]}, avatar="r")),
    pair("dual entries role cond avatar full",
         lambda m: m.licence_gate("r", {"r": [("role", "CONDITIONAL"), ("avatar", "FULL")]}, avatar="r")),
    pair("dual entries both cond",
         lambda m: m.licence_gate("r", {"r": [("role", "CONDITIONAL"), ("avatar", "CONDITIONAL")]}, avatar="r")),
    pair("triple entries", lambda m: m.licence_gate("r", {"r": [("a", "FULL"), ("b", "FULL"), ("c", "FULL")]})),
    pair("triple entries one bad",
         lambda m: m.licence_gate("r", {"r": [("a", "FULL"), ("b", "FULL"), ("c", "BLOCKED")]})),
    pair("list of strings", lambda m: m.licence_gate("r", {"r": ["FULL", "FULL"]})),
    pair("list of strings with bad", lambda m: m.licence_gate("r", {"r": ["FULL", "CONDITIONAL"]})),
    pair("two-char state string", lambda m: m.licence_gate("r", {"r": "FU"})),
    pair("malformed triple entry", lambda m: m.licence_gate("r", {"r": [("a", "FULL", "x")]})),
    pair("malformed scalar entry", lambda m: m.licence_gate("r", {"r": [7]})),
    pair("empty list entries", lambda m: m.licence_gate("r", {"r": []})),
    pair("unicode role", lambda m: m.licence_gate("rôle_é", {"rôle_é": "FULL"})),
    pair("space in role", lambda m: m.licence_gate("a b", {"a b": "FULL"})),
    pair("normalise single string", lambda m: m._normalise_entries("FULL")),
    pair("normalise none", lambda m: m._normalise_entries(None)),
    pair("normalise list strings", lambda m: m._normalise_entries(["FULL", "BLOCKED"])),
    pair("normalise pairs", lambda m: m._normalise_entries([("t", "FULL"), ["u", "BLOCKED"]])),
    pair("normalise bad shapes", lambda m: m._normalise_entries([("a", "b", "c"), 5, None])),
    pair("normalise tuple input", lambda m: m._normalise_entries(("FULL", "FULL"))),
]

AUDIT_PAYLOADS = [
    ("single asset", {"assets": [{"asset_id": "r", "asset_type": "role", "licence_state": "FULL"}]}),
    ("missing asset_type", {"assets": [{"asset_id": "r", "licence_state": "FULL"}]}),
    ("duplicate id", {"assets": [
        {"asset_id": "ceo_daily_bread", "asset_type": "avatar", "licence_state": "CONDITIONAL"},
        {"asset_id": "ceo_daily_bread", "asset_type": "role", "licence_state": "FULL"},
    ]}),
    ("no assets key", {}),
    ("empty assets", {"assets": []}),
    ("extra fields", {"assets": [{"asset_id": "r", "asset_type": "role", "licence_state": "FULL",
                                  "readiness_score": 91, "path": "x.md"}], "generated": "now"}),
]


class LicenceGateCharacterisation(Characterised):
    def test_gate_matches_kernel(self):
        self.run_cases(LICENCE_CASES)

    def test_parse_matches_kernel_load_licences(self):
        """``parse_licences`` must produce exactly what ``load_licences`` produces."""
        for label, payload in AUDIT_PAYLOADS:
            with self.subTest(case=label):
                fake = mock.Mock(returncode=0, stdout=json.dumps(payload), stderr="")
                with mock.patch.object(K.subprocess, "run", return_value=fake):
                    kernel_register = K.load_licences()
                self.assertEqual(G.parse_licences(payload), kernel_register)
                self.assertEqual(list(G.parse_licences(payload)), list(kernel_register),
                                 "ordering of register ids differs")

    def test_gate_on_kernel_built_register(self):
        """Feed the gate a register the KERNEL built, so an input-shape bug cannot mask a
        gate divergence."""
        payload = AUDIT_PAYLOADS[2][1]
        fake = mock.Mock(returncode=0, stdout=json.dumps(payload), stderr="")
        with mock.patch.object(K.subprocess, "run", return_value=fake):
            register = K.load_licences()
        for avatar in ("ceo_daily_bread", None):
            with self.subTest(avatar=avatar):
                self.assert_same(
                    f"kernel-built register avatar={avatar}",
                    lambda: K.licence_gate("ceo_daily_bread", register, avatar=avatar),
                    lambda: G.licence_gate("ceo_daily_bread", register, avatar=avatar),
                )

    def test_known_divergence_unparseable_audit_json(self):
        """Recorded divergence, by design: the JSON failure stays with the caller.

        ``load_licences`` raises ``SystemExit`` on unparseable audit output
        (runner.py:119-122). ``parse_licences`` takes already-parsed data, so it has no
        decode step to fail on - the harness service must keep that refusal at its own
        boundary rather than lose it in the extraction.
        """
        fake = mock.Mock(returncode=1, stdout="segfault, not json", stderr="")
        with mock.patch.object(K.subprocess, "run", return_value=fake):
            with self.assertRaises(SystemExit):
                K.load_licences()


# --------------------------------------------------------------------------- P8


class BoundaryCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="gaot-char-")
        root = pathlib.Path(cls._tmp.name).resolve()
        for name in ("docs", "docs_archive", "unit1", "unit10", "unit1_backup", "boards"):
            (root / name).mkdir()
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()


class OutsideBoundaryCharacterisation(BoundaryCase, Characterised):
    def cases(self):
        root = self.root
        docs = root / "docs"
        changed_sets = {
            "inside": [str(docs / "a.md")],
            "nested inside": [str(docs / "x" / "y" / "a.md")],
            "outside": [str(root / "other" / "a.md")],
            "boundary root itself": [str(docs)],
            "docs_archive prefix": [str(root / "docs_archive" / "a.md")],
            "unit10 vs unit1": [str(root / "unit10" / "a.md")],
            "unit1_backup vs unit1": [str(root / "unit1_backup" / "a.md")],
            "mixed": [str(docs / "a.md"), str(root / "docs_archive" / "b.md")],
            "deleted inside": [str(docs / "gone.md") + "  [DELETED]"],
            "deleted outside": [str(root / "docs_archive" / "gone.md") + "  [DELETED]"],
            "case differs": [str(docs).upper() + "\\A.MD"],
            "parent traversal": [str(docs / ".." / "boards" / "a.md")],
            "empty": [],
            "empty string path": [""],
            "relative path": ["docs/a.md"],
            "drive-relative": ["docs/../boards/a.md"],
        }
        out = []
        for label, changed in changed_sets.items():
            out.append(pair(f"{label} / docs boundary",
                            lambda m, c=changed: m.outside_boundary(c, docs)))
        out.append(pair("empty boundary", lambda m: m.outside_boundary([str(docs / "a.md")], "")))
        out.append(pair("trailing separator boundary",
                        lambda m: m.outside_boundary([str(docs / "a.md")], str(docs) + "\\")))
        out.append(pair("path object input (both must reject)",
                        lambda m: m.outside_boundary([docs / "a.md"], docs)))
        return out

    def test_matches_kernel(self):
        self.run_cases(self.cases())

    def test_cwd_dependence_is_the_kernels_not_the_extractions(self):
        """Both implementations resolve relative input against the CWD, identically.

        A relative change path against an absolute boundary flips verdict with the
        process CWD. That is why ``outside_boundary`` documents the requirement for
        absolute paths instead of "fixing" it here: the kernel does the same thing, and
        an extraction that anchored relative input would silently admit paths the
        product flags. This test asserts the two agree in BOTH directories, so the
        dependency is evidenced as shared rather than assumed.
        """
        docs = self.root / "docs"
        elsewhere = pathlib.Path(tempfile.gettempdir()).resolve()
        verdicts = {}
        for where in (self.root, elsewhere):
            previous = os.getcwd()
            os.chdir(where)
            try:
                kernel = observe(lambda: K.outside_boundary(["docs/a.md"], docs))
                extracted = observe(lambda: G.outside_boundary(["docs/a.md"], docs))
                verdicts[where] = extracted
            finally:
                os.chdir(previous)
            self.assertEqual(extracted, kernel,
                             f"divergence on relative input with CWD={where}")
        self.assertNotEqual(verdicts[self.root], verdicts[elsewhere],
                            "the CWD no longer changes the verdict for a relative change "
                            "path; retire the note, but check the kernel first")


class DiffSnapshotCharacterisation(Characterised):
    def test_matches_kernel(self):
        cases = [
            pair("identical", lambda m: m.diff_snapshot({"p": 1.0}, {"p": 1.0})),
            pair("empty", lambda m: m.diff_snapshot({}, {})),
            pair("new", lambda m: m.diff_snapshot({}, {"p": 1.0})),
            pair("modified", lambda m: m.diff_snapshot({"p": 1.0}, {"p": 2.0})),
            pair("deleted", lambda m: m.diff_snapshot({"p": 1.0}, {})),
            pair("sorted output", lambda m: m.diff_snapshot({"b": 1.0, "a": 1.0, "z": 3.0},
                                                            {"a": 9.0, "c": 2.0})),
            pair("deleted marker already in key",
                 lambda m: m.diff_snapshot({"p  [DELETED]": 1.0}, {})),
        ]
        self.run_cases(cases)


class IgnoreConcurrentCharacterisation(BoundaryCase, Characterised):
    def cases(self):
        root = self.root
        changed = [
            str(root / "_beads" / "x.json"),
            str(root / "_beads" / "deep" / "y.json"),
            str(root / "docs" / "a.md"),
            str(root / "_beads" / "gone.json") + "  [DELETED]",
            str(pathlib.Path(tempfile.gettempdir()).resolve() / "outside" / "z.json"),
        ]
        glob_sets = [[], ["_beads/*"], ["_beads/**"], ["**"], ["docs/*", "_beads/*"], ["*.json"]]
        out = []
        for globs in glob_sets:
            out.append((
                f"globs={globs}",
                lambda g=globs: K.ignore_concurrent(changed, g),
                lambda g=globs: G.ignore_concurrent(changed, g, K.GENESIS_ROOT),
            ))
        return out

    def test_matches_kernel(self):
        """Signature divergence #2: the root is passed in, so the kernel's own
        GENESIS_ROOT is supplied to both and the outputs must be identical."""
        self.run_cases(self.cases())


# --------------------------------------------------------------------------- P6


class CostMeterStub:
    """A stand-in for ``cost_meter.py check --share``, including both of its contracts.

    Implements exactly the contract at cost_meter.py:154-171:

    * exit 1 iff ``units > budget`` (:164) - which
      ``test_cost_meter_contract_is_still_the_one_modelled`` verifies against the real
      source, otherwise this stub would be testing itself;
    * with NO telemetry root, ``iter_usage`` walks an empty tree, sums 0 and prints
      ``BUDGET OK 0 / budget units`` with exit 0. That is not a modelling choice: it is
      what the real meter does (executed - see
      ``test_real_meter_reports_ok_with_no_telemetry``), and it is why the kernel
      admits spend it never measured. Reproducing it is the only way the kernel side of
      this characterisation stays honest.
    """

    def __init__(self, units, budget, telemetry_present=True):
        self.units = units
        self.budget = budget
        self.telemetry_present = telemetry_present

    def __call__(self, argv, **kwargs):
        assert "cost_meter.py" in str(argv[1]), f"unexpected subprocess: {argv}"
        assert "check" in argv, f"unexpected cost_meter command: {argv}"
        if not self.telemetry_present:
            line = f"BUDGET OK        0 / {self.budget:,.0f} units (0.0%) in last 5.0h"
            return mock.Mock(returncode=0, stdout=line, stderr="")
        over = self.units > self.budget
        line = (f"BUDGET EXCEEDED  {self.units:,.0f} / {self.budget:,.0f} units"
                if over else f"BUDGET OK        {self.units:,.0f} / {self.budget:,.0f} units")
        return mock.Mock(returncode=1 if over else 0, stdout=line, stderr="")


class BudgetGateCharacterisation(Characterised):
    PAIRS = [
        ("well under", 0, REAL_LIMIT),
        ("half", 13_000_000, REAL_LIMIT),
        # The real boundary is 26,649,451.2, not 26,649,451: the case that used to be
        # labelled "exactly at limit" was 0.2 units under it and tested nothing.
        ("exactly at the real limit", REAL_LIMIT, REAL_LIMIT),
        ("a tenth over the real limit", REAL_LIMIT + 0.1, REAL_LIMIT),
        ("one unit over the real limit", REAL_LIMIT + 1, REAL_LIMIT),
        ("whole unit under the real limit", 26_649_451, REAL_LIMIT),
        ("far over", 40_000_000, REAL_LIMIT),
        ("tiny limits", 1, 1),
        ("over tiny", 2, 1),
        ("float usage", 99.5, 100.0),
        ("float over", 100.5, 100.0),
    ]

    def test_matches_kernel_decision(self):
        for label, units, budget in self.PAIRS:
            with self.subTest(case=label):
                stub = CostMeterStub(units, budget)
                with mock.patch.object(K.subprocess, "run", stub):
                    kernel_verdict = K.budget_ok(lambda _msg: None)
                self.assertIsInstance(kernel_verdict, bool,
                                      "kernel budget_ok no longer returns a bare bool")
                self.assertEqual(G.budget_ok(units, budget), kernel_verdict,
                                 f"budget divergence at {label}: "
                                 f"kernel={kernel_verdict} extracted={G.budget_ok(units, budget)}")

    def test_unmeasured_spend_is_refused_where_the_kernel_admits(self):
        """The one deliberate divergence, and it is in the safe direction.

        The kernel returns ``cost_meter.returncode == 0``. A meter with no telemetry
        root exits 0 while printing ``BUDGET OK 0``, so the KERNEL's breaker is open
        on a machine with no cost data - the fail-open has a kernel counterpart at
        runner.py:285-290, contrary to the earlier note that claimed it did not. The
        extracted gate is therefore STRICTER, never more permissive: it refuses what
        the kernel admits and agrees with the kernel on every measured input.
        """
        stub = CostMeterStub(0, REAL_LIMIT, telemetry_present=False)
        with mock.patch.object(K.subprocess, "run", stub):
            kernel_verdict = K.budget_ok(lambda _msg: None)
        self.assertTrue(kernel_verdict,
                        "expected the kernel to fail OPEN with no telemetry root; if it "
                        "now fails closed, this divergence note can be retired")
        no_data = G.Spend.unmeasured("cost_meter reported OK with no telemetry root")
        self.assertFalse(G.budget_ok(no_data, REAL_LIMIT))
        line = f"BUDGET OK        0 / {REAL_LIMIT:,.0f} units (0.0%) in last 5.0h"
        decoded = G.decode_cost_meter_check(line, 0, telemetry_root_present=False)
        self.assertFalse(decoded.measured)
        self.assertFalse(G.budget_ok(decoded, REAL_LIMIT))

    def test_at_limit_boundary_agrees_with_the_kernel(self):
        """At the real limit the kernel and the gate both pass; +0.1 both refuse."""
        for units, expected in ((REAL_LIMIT, True), (REAL_LIMIT + 0.1, False)):
            with self.subTest(units=units):
                stub = CostMeterStub(units, REAL_LIMIT)
                with mock.patch.object(K.subprocess, "run", stub):
                    self.assertEqual(K.budget_ok(lambda _m: None), expected)
                self.assertEqual(G.budget_ok(units, REAL_LIMIT), expected)

    def test_cost_meter_contract_is_still_the_one_modelled(self):
        """Assumption witness. If cost_meter's exit rule or its budget constants change,
        the characterisation above silently stops meaning anything - so they are read
        out of the real source here."""
        self.assertTrue(COST_METER_PATH.is_file(), f"cost_meter moved: {COST_METER_PATH}")
        source = COST_METER_PATH.read_text(encoding="utf-8")
        self.assertIn("if units > budget:", source,
                      "cost_meter no longer exits 1 on 'units > budget'; "
                      "re-derive budget_ok's predicate before trusting its tests")
        self.assertIn("return 1", source)

        units_match = re.search(r"WINDOW_BUDGET_UNITS\s*=\s*([\d_]+)", source)
        share_match = re.search(r"GAOT1_SHARE\s*=\s*([\d.]+)", source)
        self.assertIsNotNone(units_match, "WINDOW_BUDGET_UNITS moved or renamed")
        self.assertIsNotNone(share_match, "GAOT1_SHARE moved or renamed")
        derived = int(units_match.group(1).replace("_", "")) * float(share_match.group(1))
        self.assertAlmostEqual(
            derived, REAL_LIMIT, places=3,
            msg="the real GAOT-1 window limit changed; the at-limit tests are pinned to it")
        self.assertNotAlmostEqual(
            derived, 26_649_451, places=3,
            msg="the limit is fractional (26,649,451.2): 26,649,451 is NOT on the boundary")

    def test_real_meter_reports_ok_with_no_telemetry(self):
        """Executed evidence for the measured/unmeasured split - the real meter, not a stub.

        Run with its telemetry root pointed at an empty directory, ``check`` prints
        ``BUDGET OK 0 / 26,649,451 units`` and exits 0, while ``baseline`` on the same
        empty root prints ``No usage telemetry found.`` and exits 1. The meter knows the
        difference; ``check`` discards it, so its 0 is unmeasured spend.
        """
        if not COST_METER_PATH.is_file():
            self.skipTest(f"cost_meter not present at {COST_METER_PATH}")

        with tempfile.TemporaryDirectory(prefix="gaot-no-telemetry-") as empty_home:
            env = dict(os.environ, USERPROFILE=empty_home, HOME=empty_home)

            def meter(*args):
                return subprocess.run([sys.executable, str(COST_METER_PATH), *args],
                                      capture_output=True, text=True, env=env, timeout=180)

            check = meter("check", "--hours", "5", "--share")
            baseline = meter("baseline", "--hours", "5")

        self.assertEqual(check.returncode, 0,
                         f"cost_meter check changed: {check.stdout}{check.stderr}")
        self.assertRegex(check.stdout.replace("\r", ""), r"BUDGET OK\s+0\s*/",
                         "an empty telemetry root no longer reports 0 units")
        self.assertEqual(baseline.returncode, 1,
                         f"baseline no longer distinguishes no-telemetry: {baseline.stdout}")
        self.assertIn(G.NO_TELEMETRY_MARKER, baseline.stdout)

        spend = G.decode_cost_meter_check(check.stdout, check.returncode,
                                          telemetry_root_present=False)
        self.assertFalse(spend.measured, "OK 0 with no data source must decode as unmeasured")
        self.assertFalse(G.budget_ok(spend, REAL_LIMIT),
                         "the breaker must hold when the meter has nothing to read")

    def test_stub_reproduces_the_documented_exit_codes(self):
        self.assertEqual(CostMeterStub(10, 10)(["python", "cost_meter.py", "check"]).returncode, 0)
        self.assertEqual(CostMeterStub(11, 10)(["python", "cost_meter.py", "check"]).returncode, 1)
        no_data = CostMeterStub(0, 10, telemetry_present=False)(["python", "cost_meter.py", "check"])
        self.assertEqual(no_data.returncode, 0)
        self.assertIn("BUDGET OK", no_data.stdout)


# --------------------------------------------------------------------------- P5/P8


def complete_evidence():
    return {
        "worker": "hermes_rlm",
        "provider_receipts": [{"status": "success"}, {"status": "success"}],
        "session_id": "gaot-RUN-WU-01-attempt-1",
        "session": None,
        "packet_id": "pkt-01",
        "role_activation_valid": True,
        "artifact_present": True,
        "artifact_contract_ok": True,
        "boundary_violations": 0,
        "timeout_status": "within_budget",
        "budget_status": "passed",
        "escalation_status": "none",
        "beads_receipt": {"chain_valid": True, "status": "completed"},
    }


EVIDENCE_MUTATIONS = {
    "complete": lambda e: None,
    "empty": lambda e: e.clear(),
    "dry run": lambda e: e.update(dry_run=True),
    "dry run false": lambda e: e.update(dry_run=False),
    "wrong worker": lambda e: e.update(worker="deepseek"),
    "no worker": lambda e: e.pop("worker"),
    "receipt error": lambda e: e.update(provider_receipts=[{"status": "error"}]),
    "receipt mixed": lambda e: e.update(provider_receipts=[{"status": "success"}, {"status": "error"}]),
    "receipt empty": lambda e: e.update(provider_receipts=[]),
    "receipt missing status": lambda e: e.update(provider_receipts=[{"detail": "x"}]),
    "receipt not a list": lambda e: e.update(provider_receipts="success"),
    "session only": lambda e: e.pop("session_id"),
    "session via legacy key": lambda e: e.update(session_id=None, session="sess-1"),
    "no session at all": lambda e: e.update(session_id=None, session=None),
    "no packet": lambda e: e.update(packet_id=None),
    "role activation truthy string": lambda e: e.update(role_activation_valid="true"),
    "role activation missing": lambda e: e.pop("role_activation_valid"),
    "artifact absent": lambda e: e.update(artifact_present=False),
    "artifact contract bad": lambda e: e.update(artifact_contract_ok=False),
    "boundary violated": lambda e: e.update(boundary_violations=1),
    "boundary missing": lambda e: e.pop("boundary_violations"),
    "boundary none": lambda e: e.update(boundary_violations=None),
    "timeout breached": lambda e: e.update(timeout_status="breached"),
    "timeout missing": lambda e: e.pop("timeout_status"),
    "budget not checked": lambda e: e.update(budget_status="not_checked"),
    "escalation resolved": lambda e: e.update(escalation_status="resolved"),
    "beads chain invalid": lambda e: e.update(beads_receipt={"chain_valid": False, "status": "completed"}),
    "beads open": lambda e: e.update(beads_receipt={"chain_valid": True, "status": "open"}),
    "beads empty": lambda e: e.update(beads_receipt={}),
    "several missing": lambda e: e.update(artifact_present=False, boundary_violations=2,
                                          beads_receipt={"chain_valid": True, "status": "failed"}),
}


class CompletionGateCharacterisation(Characterised):
    def test_matches_kernel_including_the_evidence_mutation(self):
        for label, mutate in EVIDENCE_MUTATIONS.items():
            with self.subTest(case=label):
                kernel_evidence = complete_evidence()
                mutate(kernel_evidence)
                extracted_evidence = copy.deepcopy(kernel_evidence)

                def kernel_call(ev=kernel_evidence):
                    result = K.completion_gate(ev)
                    return result, ev.get("completion_missing"), sorted(ev)

                def extracted_call(ev=extracted_evidence):
                    result = G.completion_gate(ev)
                    return result, ev.get("completion_missing"), sorted(ev)

                self.assert_same(label, kernel_call, extracted_call)

    def test_evidence_none_raises_in_both(self):
        self.assert_same("evidence is None",
                         lambda: K.completion_gate(None),
                         lambda: G.completion_gate(None))


class ClassifyCharacterisation(Characterised):
    TEXTS = [
        "",
        None,
        "plain report text",
        "ESCALATE: which key signs this?",
        "escalate: lower case",
        "Escalate: mixed case",
        "**ESCALATE: bold question**",
        "### ESCALATE: heading question",
        "- ESCALATE: bullet question",
        "* ESCALATE: star bullet",
        "> ESCALATE: quoted question",
        "   ESCALATE: indented",
        "`ESCALATE: backticked`",
        "1. ESCALATE: numbered list",
        "ESCALATE:",
        "ESCALATE",
        "ESCALATE:    ",
        "ESCALATE:no space after colon",
        "ESCALATE: trailing decoration **",
        "ESCALATE: one\nWAIVE: two",
        "ESCALATE: dup\nESCALATE: dup",
        "ESCALATION: not a marker",
        "WAIVE: line coverage - no harness",
        "**WAIVE: bold waive**",
        "prose first\n\nESCALATE: the real question\n\nmore prose",
        "prose\r\nESCALATE: crlf line endings\r\nmore",
        "ESCALATE: question with: a colon inside",
        "  * **ESCALATE: stacked decoration**  ",
        "text ESCALATE: mid line marker",
        "## Findings\n\nAll good.\n\nWAIVE: criterion 3 - impossible",
        "ESCALATE: ünïcode question",
        "\n\n\n",
        "   ",
        # GAOT-2 defect 002: marker COMBINATIONS. Both copies must apply the same rule -
        # any ESCALATE wins, duplicates of the same statement collapse, two different
        # ESCALATE questions contradict, multiple WAIVEs are normal.
        "WAIVE: the ratio - no denominator\nESCALATE: supply the log",
        "ESCALATE: supply the log\nWAIVE: the ratio",
        "**WAIVE:** ratio\n\n**ESCALATE: supply the log**",
        "WAIVE: one\nWAIVE: two",
        "WAIVE: one\nWAIVE: one",
        "ESCALATE: supply the log\nESCALATE: supply the log",
        "ESCALATE: supply the log\nESCALATE: who owns the key?",
        "ESCALATE: supply the log.\n**ESCALATE: supply the log**",
        "WAIVE: ratio\nESCALATE: log\nWAIVE: count\nESCALATE: log",
        "WAIVE:\nESCALATE: supply the log",
        "ESCALATE: supply the log\nWAIVE:",
        "1. WAIVE: coverage unavailable\n2. ESCALATE: which log?",
    ]

    def test_matches_kernel(self):
        cases = [pair(f"text[{i}]={t!r}", lambda m, t=t: m.classify(t))
                 for i, t in enumerate(self.TEXTS)]
        self.run_cases(cases)


OUTPUT_CONTRACT_CASES = [
    ("plain", {}, "Findings.\n"),
    ("empty", {}, ""),
    ("whitespace", {}, " \n\t "),
    ("no content returned", {}, "Sorry, NO CONTENT RETURNED."),
    ("exact match", {"exact_output": "READY"}, "  READY \n"),
    ("exact mismatch", {"exact_output": "READY"}, "READY."),
    ("exact non-string", {"exact_output": 200}, " 200 "),
    ("exact None ignored", {"exact_output": None}, "anything"),
    ("over max", {"max_output_chars": 5}, "123456"),
    ("at max", {"max_output_chars": 6}, "123456"),
    ("default max", {}, "x" * 50_001),
    ("marker present", {"required_output_markers": ["## Findings"]}, "## Findings\nbody"),
    ("marker missing", {"required_output_markers": ["## Findings", "## Risk"]}, "## Findings\nbody"),
    ("markers empty list", {"required_output_markers": []}, "body"),
    ("invalid escalation", {}, "ESCALATE:"),
    ("two escalations", {}, "ESCALATE: a\nESCALATE: b"),
    ("clean escalation", {}, "ESCALATE: which key?"),
    ("waive", {}, "WAIVE: criterion - why"),
    ("unicode over max", {"max_output_chars": 3}, "éééé"),
    ("output_file set", {"output_file": "docs/X.md", "definition_of_done": ["a"]}, "body"),
    ("max_output_chars string", {"max_output_chars": "4"}, "12345"),
    # GAOT-2 defect 003: a document that QUOTES the sentinel is a document, not an
    # admission. Both conditions - length/structure and whole-text anchoring - are
    # exercised here so neither copy can regress to the substring test alone.
    ("quotes the sentinel in prose", {},
     "## (b) what the worker produced\n\nThe rerun's Worker Output section reads \"(no content "
     "returned)\", so the second run delivered nothing; the first delivered one sentence of intent."),
    ("quotes the sentinel, short", {}, "It said (no content returned) and stopped."),
    ("sentinel alone", {}, "(no content returned)"),
    ("sentinel with lead-in", {}, "Sorry - no content returned."),
    ("sentinel with copula", {}, "Error: no content was returned"),
    ("nothing returned", {}, "nothing was returned"),
    ("empty in a fence", {}, "```\n(no content returned)\n```"),
    ("sentinel plus a second line of prose", {},
     "(no content returned)\n\nError: the model timed out after 150s."),
    # declared SHAPE - these are the refusals the loose token test could never make
    ("declared heading present", {"required_sections": ["verdict"]},
     "# Review\n\n## (a) Verdict\n\nREVISE.\n"),
    ("declared heading only in prose", {"required_sections": ["verdict"]},
     "# Review\n\nThe verdict section is missing.\n"),
    ("declared headings plural, one absent", {"required_headings": ["Verdict", "Count"]},
     "## Verdict\n\nREVISE\n"),
    ("table satisfies declared shape", {"required_table": {"columns": ["asset_id", "state"], "min_rows": 2}},
     "| asset_id | state |\n|---|---|\n| a | FULL |\n| b | CONDITIONAL |\n"),
    ("table too few rows", {"required_table": {"columns": ["asset_id"], "min_rows": 3}},
     "| asset_id |\n|---|\n| a |\n| b |\n"),
    ("table missing a column", {"required_table": {"columns": ["asset_id", "readiness"]}},
     "| asset_id | state |\n|---|---|\n| a | FULL |\n"),
    ("declared table but prose only", {"required_table": {"columns": ["asset_id"]}},
     "No table was produced; here is a sentence instead.\n"),
    ("declared shape and an escalation", {"required_sections": ["question"]},
     "## Question\n\nESCALATE: which log?\n"),
]


class OutputContractCharacterisation(Characterised):
    def test_matches_kernel(self):
        cases = [pair(f"{label}", lambda m, u=unit, t=text: m.output_contract_check(u, t))
                 for label, unit, text in OUTPUT_CONTRACT_CASES]
        cases.append(pair("text None raises", lambda m: m.output_contract_check({}, None)))
        cases.append(pair("unit None raises", lambda m: m.output_contract_check(None, "x")))
        self.run_cases(cases)


# --------------------------------------------------------------------- live data


PERSIST_CASES = [
    ("completed reply", {"output_file": "docs/X.md"}, {"result": "body", "is_error": False}, True, False, "hermes_rlm"),
    ("escalated reply", {"output_file": "docs/X.md"},
     {"result": "43 rows\n\nESCALATE: is saturation a defect?", "is_error": False}, True, False, "hermes_rlm"),
    ("waived reply", {"output_file": "docs/X.md"},
     {"result": "partial\n\nWAIVE: the ratio", "is_error": False}, True, False, "hermes_rlm"),
    ("contract failed", {"output_file": "docs/X.md"}, {"result": "ESCALATE:", "is_error": False}, False, False,
     "hermes_rlm"),
    ("provider error", {"output_file": "docs/X.md"}, {"result": "", "is_error": True}, True, False, "hermes_rlm"),
    ("empty reply", {"output_file": "docs/X.md"}, {"result": "  \n", "is_error": False}, True, False, "hermes_rlm"),
    ("dry run", {"output_file": "docs/X.md"}, {"result": "body", "is_error": False}, True, True, "hermes_rlm"),
    ("no output_file", {}, {"result": "body", "is_error": False}, True, False, "hermes_rlm"),
    ("foreign worker", {"output_file": "docs/X.md"}, {"result": "body", "is_error": False}, True, False, "cdp"),
    ("no worker result", {"output_file": "docs/X.md"}, None, True, False, "hermes_rlm"),
]


class PersistDecisionCharacterisation(Characterised):
    """GAOT-2 defect 005: both copies must agree on when the kernel writes to disk.

    The rule being compared is "stopping must not destroy the work": an escalated or waived
    reply with a passing contract is WRITTEN, which is why the escalated rows above expect
    True. The old kernel skipped the write for exactly those rows and threw SB-09's 43
    correct rows away.
    """

    def test_matches_kernel(self):
        for label, unit, data, contract_ok, dry_run, worker in PERSIST_CASES:
            with self.subTest(case=label):
                self.assert_same(
                    label,
                    lambda u=unit, d=data, c=contract_ok, y=dry_run, w=worker:
                        K.persist_decision(u, d, c, y, w)[0],
                    lambda u=unit, d=data, c=contract_ok, y=dry_run, w=worker:
                        G.persist_decision(u, d, c, y, w)[0],
                )

    def test_escalation_is_written_in_both(self):
        """The defect, pinned: the escalated case must be a write in BOTH copies."""
        data = {"result": "43 rows sorted\n\nESCALATE: governance question", "is_error": False}
        unit = {"output_file": "docs/X.md"}
        self.assertTrue(K.persist_decision(unit, data, True, False, "hermes_rlm")[0])
        self.assertTrue(G.persist_decision(unit, data, True, False, "hermes_rlm")[0])


USAGE_RECEIPTS = [
    ("no receipts", []),
    ("receipt without usage", [{"model_used": "m", "status": "success"}]),
    ("usage empty dict", [{"model_used": "m", "usage": {}}]),
    ("one receipt", [{"model_used": "m", "usage": {"prompt_tokens": 100, "completion_tokens": 20}}]),
    ("two receipts", [{"model_used": "m", "usage": {"prompt_tokens": 863, "completion_tokens": 13,
                                                    "total_tokens": 876}},
                      {"model_used": "m", "usage": {"prompt_tokens": 4_236, "completion_tokens": 1_252,
                                                    "total_tokens": 5_488}}]),
    ("two models", [{"model_used": "a", "usage": {"prompt_tokens": 10, "completion_tokens": 1}},
                    {"model_used": "b", "usage": {"prompt_tokens": 20, "completion_tokens": 2}}]),
    ("provider-reported cost", [{"model_used": "m", "total_cost_usd": 0.0123,
                                 "usage": {"prompt_tokens": 5, "completion_tokens": 1}}]),
    ("boolean token count", [{"model_used": "m", "usage": {"prompt_tokens": True, "completion_tokens": 3}}]),
    ("string token count", [{"model_used": "m", "usage": {"prompt_tokens": "100"}}]),
]


class UsageReceiptCharacterisation(Characterised):
    """GAOT-2 defect 004: tokens are measured in both copies, and never invented.

    The kernel's default price source is ``pricing.json`` beside the runner; a pure module
    cannot read the disk, so the compared calls pass ``prices`` explicitly. The divergence
    for the DEFAULT (no prices passed) is asserted in
    ``test_unpriced_default_is_unmeasured_in_both``.
    """

    PRICES = {"m": {"prompt_per_mtok": 0.14, "completion_per_mtok": 0.28},
              "a": {"prompt_per_mtok": 1.0, "completion_per_mtok": 2.0},
              "b": {"prompt_per_mtok": 3.0, "completion_per_mtok": 4.0}}

    def test_matches_kernel_with_prices(self):
        for label, receipts in USAGE_RECEIPTS:
            with self.subTest(case=label):
                self.assert_same(
                    label,
                    lambda r=receipts: K.usage_receipt(r, self.PRICES),
                    lambda r=receipts: G.usage_receipt(r, self.PRICES),
                )

    def test_matches_kernel_without_prices(self):
        for label, receipts in USAGE_RECEIPTS:
            with self.subTest(case=label):
                self.assert_same(
                    label,
                    lambda r=receipts: K.usage_receipt(r, {}),
                    lambda r=receipts: G.usage_receipt(r, {}),
                )

    def test_unpriced_default_is_unmeasured_in_both(self):
        """No price source -> cost None with a reason. Neither copy may default to 0.0."""
        receipts = [{"model_used": "unpriced-model", "usage": {"prompt_tokens": 10, "completion_tokens": 2}}]
        for module in (K, G):
            record = module.usage_receipt(receipts, {})
            self.assertIsNone(record["cost_usd"])
            self.assertFalse(record["cost_measured"])
            self.assertTrue(record["cost_reason"])
            self.assertEqual(record["usage"]["total_tokens"], 12)


class LiveRegisterCharacterisation(Characterised):
    """The 2026-08-18 order-dependent defect, on the real certification register.

    Not hermetic: it reads the live register through the kernel's own loader. It is the
    only case that proves the extraction agrees with the kernel on the state distribution
    that actually ships (43 ids with an avatar+role pair, 11 of them FULL role /
    CONDITIONAL avatar at extraction time). Skipped, loudly, if the audit cannot run.
    """

    @classmethod
    def setUpClass(cls):
        try:
            cls.register = K.load_licences()
        except Exception as exc:  # noqa: BLE001
            raise unittest.SkipTest(f"live certification register unavailable: {exc}")
        if not cls.register:
            raise unittest.SkipTest("live certification register is empty")

    def test_gate_over_every_registered_id(self):
        compared = 0
        for asset_id in sorted(self.register):
            for avatar in (None, asset_id):
                with self.subTest(asset_id=asset_id, avatar=avatar):
                    self.assert_same(
                        f"{asset_id}/{avatar}",
                        lambda: K.licence_gate(asset_id, self.register, avatar=avatar),
                        lambda: G.licence_gate(asset_id, self.register, avatar=avatar),
                    )
                    compared += 1
        self.assertGreater(compared, 0, "no registered ids were compared")

    def test_gate_over_crossed_ids(self):
        """Every id with two disagreeing entries: the case the ordering bug would have
        silently admitted."""
        crossed = [asset_id for asset_id, entries in self.register.items()
                   if len({state for _, state in entries}) > 1]
        for asset_id in crossed:
            with self.subTest(asset_id=asset_id):
                self.assert_same(
                    f"crossed {asset_id}",
                    lambda: K.licence_gate(asset_id, self.register, avatar=asset_id),
                    lambda: G.licence_gate(asset_id, self.register, avatar=asset_id),
                )
                # and the gate must actually refuse it, in both
                self.assertFalse(K.licence_gate(asset_id, self.register, avatar=asset_id)[0])
                self.assertFalse(G.licence_gate(asset_id, self.register, avatar=asset_id)[0])

    def test_parse_agrees_with_live_loader(self):
        proc = subprocess.run([sys.executable, str(REPO / "_warehouse" / "tools" / "role_harness_audit.py"),
                               "--json"], capture_output=True, text=True, cwd=str(REPO))
        if proc.returncode != 0:
            self.skipTest(f"audit tool exited {proc.returncode}")
        self.assertEqual(G.parse_licences(json.loads(proc.stdout)), self.register)


if __name__ == "__main__":
    unittest.main(verbosity=2)
