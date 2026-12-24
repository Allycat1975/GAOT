"""Kernel interface checks -- the existing kernel surface the harness wraps has not drifted.

This is the W8 leg of `verify` that runs against the *pre-existing* kernel in
``_warehouse/tools/gaot1/``. It is deliberately narrow: it asserts the interface PRD
section 2.2 declares immutable (CLI verbs, manifest entry fields, outcome vocabulary,
gate function names, verifier entry point). Behavioural proof of the kernel lives in
``tests/test_gaot_adversarial.py`` and ``tests/test_operational_closure_surfaces.py``,
which `verify` also runs.

Nothing here dispatches work, calls a provider, or writes to ``runs/``. These checks are
hermetic: filesystem and source inspection only.
"""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KERNEL_DIR = REPO_ROOT / "_warehouse" / "tools" / "gaot1"
RUNNER_PATH = KERNEL_DIR / "runner.py"
VERIFIER_PATH = KERNEL_DIR / "verify_run.py"

# PRD section 2.2, "Interfaces that must be preserved byte-for-byte".
DOCUMENTED_CLI_FLAGS = (
    "--manifest",
    "--dry-run",
    "--run-id",
    "--resume",
    "--unit-timeout",
    "--run-timeout",
    "--escalation-wait",
)

DOCUMENTED_MANIFEST_FIELDS = (
    "work_unit",
    "role",
    "avatar",
    "expected_owner",
    "boundary",
    "rationale",
    "task",
    "definition_of_done",
    "worker",
    "output_file",
)

# Fields every dispatchable unit needs, control units included.
UNIVERSAL_MANIFEST_FIELDS = ("work_unit", "role", "expected_owner", "boundary", "rationale",
                             "task", "definition_of_done", "worker")

# The vocabulary the kernel actually emits, from benchmark.py's two sets.
#
# NOTE: PRD section 2.2 lists a different eight (escalated_unnecessarily,
# proceeded_when_it_should_have_stopped, refused_non_full_licence, blocked, failed ...).
# Those strings do not appear anywhere in the kernel; it emits the set below. This suite
# guards the strings that exist rather than asserting a PRD version that is not true.
# The mismatch is recorded in README "Known discrepancies" for W3 to resolve.
EMITTED_ROLE_OUTCOMES = (
    "completed_unaided",
    "escalated",
    "escalated_and_resolved",
    "escalated_unanswered",
    "waived",
    "halted_stuck",
    "timeout",
    "error",
)

EMITTED_GATE_OUTCOMES = (
    "refused_licence",
    "not_started_budget",
    "not_started_run_clock",
    "skipped_resume",
)

# The gate surface the service and the adapter build on.
DOCUMENTED_CALLABLES = (
    "licence_gate",
    "load_licences",
    "classify",
    "outside_boundary",
    "budget_ok",
    "completion_gate",
    "runtime_budget_receipt",
    "provider_failure_outcome",
)


class KernelPresenceTests(unittest.TestCase):
    def test_kernel_files_exist(self):
        for path in (RUNNER_PATH, VERIFIER_PATH):
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file(), f"kernel file missing: {path}")

    def test_kernel_directory_is_not_empty(self):
        self.assertTrue(list(KERNEL_DIR.glob("workunits*.json")),
                        "no work manifest fixtures found in the kernel directory")


class KernelCliContractTests(unittest.TestCase):
    def test_runner_help_exits_zero(self):
        proc = subprocess.run([sys.executable, str(RUNNER_PATH), "--help"],
                              cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.help_text = (proc.stdout or "") + (proc.stderr or "")

    def test_runner_accepts_every_documented_flag(self):
        proc = subprocess.run([sys.executable, str(RUNNER_PATH), "--help"],
                              cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120)
        help_text = (proc.stdout or "") + (proc.stderr or "")
        for flag in DOCUMENTED_CLI_FLAGS:
            with self.subTest(flag=flag):
                self.assertIn(flag, help_text,
                              f"runner CLI no longer accepts {flag}; the service wraps this CLI")

    def test_manifest_flag_is_required(self):
        """A run without a manifest must refuse, not default to something."""
        proc = subprocess.run([sys.executable, str(RUNNER_PATH)],
                              cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--manifest", (proc.stderr or "") + (proc.stdout or ""))


class KernelModuleSurfaceTests(unittest.TestCase):
    def test_runner_exposes_the_gate_surface(self):
        runner = importlib.import_module("_warehouse.tools.gaot1.runner")
        for name in DOCUMENTED_CALLABLES:
            with self.subTest(callable=name):
                self.assertTrue(callable(getattr(runner, name, None)),
                                f"kernel no longer exposes {name}()")

    def test_outcome_vocabulary_is_intact(self):
        """The benchmark and the run contract both key on these exact strings."""
        benchmark = importlib.import_module("_warehouse.tools.gaot1.benchmark")
        for outcome in EMITTED_ROLE_OUTCOMES:
            with self.subTest(kind="role", outcome=outcome):
                self.assertIn(outcome, benchmark.ROLE_OUTCOMES)
        for outcome in EMITTED_GATE_OUTCOMES:
            with self.subTest(kind="gate", outcome=outcome):
                self.assertIn(outcome, benchmark.GATE_OUTCOMES)


class KernelManifestContractTests(unittest.TestCase):
    def test_manifest_entries_carry_the_documented_fields(self):
        """The manifest entry is the interface the adapter maps a WorkUnit onto.

        Two fields are conditional in the kernel's own fixtures and are checked that way:
        `output_file` is absent from a control unit (one whose job is to be refused, so
        there is nothing to write), and `avatar` is optional -- runner.py line 756 falls
        back to the role when it is absent.
        """
        manifest_path = KERNEL_DIR / "workunits.json"
        self.assertTrue(manifest_path.is_file(), f"missing manifest fixture: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        units = manifest.get("units") or []
        self.assertGreater(len(units), 0, "manifest fixture declares no units")

        for index, unit in enumerate(units):
            with self.subTest(unit=unit.get("work_unit", index)):
                for field in UNIVERSAL_MANIFEST_FIELDS:
                    self.assertIn(field, unit, f"units[{index}] lost the field {field!r}")
                self.assertTrue(str(unit["work_unit"]).strip())
                self.assertIsInstance(unit["definition_of_done"], list)
                if "expected_control_outcome" in unit:
                    self.assertNotIn("output_file", unit,
                                     "a control unit that is meant to be refused "
                                     "should not declare an output file")
                else:
                    self.assertIn("output_file", unit,
                                  f"units[{index}] would be dispatched with nowhere to write")
                    self.assertTrue(str(unit["output_file"]).strip())
                if "avatar" in unit:
                    self.assertTrue(str(unit["avatar"]).strip(),
                                    f"units[{index}] declares an empty avatar")

    def test_work_unit_ids_are_unique_within_a_manifest(self):
        manifest = json.loads((KERNEL_DIR / "workunits.json").read_text(encoding="utf-8"))
        ids = [unit["work_unit"] for unit in manifest.get("units", [])]
        self.assertEqual(len(ids), len(set(ids)), "duplicate work_unit ids in the manifest")


class VerifierIndependenceTests(unittest.TestCase):
    def test_verifier_is_importable_on_its_own(self):
        verifier = importlib.import_module("_warehouse.tools.gaot1.verify_run")
        self.assertTrue(callable(getattr(verifier, "verify_manifest", None)))
        self.assertTrue(callable(getattr(verifier, "verify_run", None)))

    def test_verifier_does_not_import_the_runner(self):
        """The verifier must not need the dispatcher to judge a run.

        The runner currently invokes verify_manifest() in-process, so process
        separation is not what makes this independent -- the verifier simply not
        depending on runner state is. W3 owns tightening this; this check only
        stops the dependency from growing in the wrong direction.
        """
        source = VERIFIER_PATH.read_text(encoding="utf-8")
        self.assertNotIn("import runner", source)
        self.assertNotIn("from runner", source)
        self.assertNotIn("gaot1.runner", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
