"""Fake-data tests for the counterfactual harness. No network, no kernel dispatch.

Run: python -m unittest discover -s _warehouse/tools/jev/counterfactual/tests -t .
  or: python _warehouse/tools/jev/counterfactual/tests/test_counterfactual.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

GENESIS_ROOT = Path(__file__).resolve().parents[5]
if str(GENESIS_ROOT) not in sys.path:
    sys.path.insert(0, str(GENESIS_ROOT))

from _warehouse.tools.jev.counterfactual import driver, labels, variants  # noqa: E402

UNIT = {
    "work_unit": "U1", "role": "ip_researcher", "avatar": "ip_researcher",
    "expected_owner": "ceo_platform_web3",
    "boundary": "FOREST/ip_pipeline/runs/FOREST-IP-20261027-0717",
    "task": "Write the idea specification using ONLY the files under 99_inputs/.",
    "definition_of_done": ["Six named sections present", "Every fact cited"],
    "worker": "hermes_rlm",
    "output_file": "FOREST/ip_pipeline/runs/FOREST-IP-20261027-0717/10_u1_intake/U1_IDEA_SPEC.md",
    "max_tokens": 4000, "max_output_chars": 12000,
    "required_headings": ["Problem", "Mechanism"],
}

FILES = ["99_inputs/00_IDEAS.md", "99_inputs/01_INTERVIEW.md",
         "99_inputs/02_STATUS.md", "99_inputs/03_MANDATE.md"]


def make_unit_manifest(tmp: Path, files=FILES) -> tuple[Path, dict]:
    boundary = tmp / UNIT["boundary"]
    for name in files:
        target = boundary / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"content of {name}\n", encoding="utf-8")
    # the unit's own declared output, already on disk: the kernel must exclude it
    own = tmp / UNIT["output_file"]
    own.parent.mkdir(parents=True, exist_ok=True)
    own.write_text("previous answer\n", encoding="utf-8")
    manifest = {"run_name": "TEST", "watch_roots": [UNIT["boundary"]],
                "ignore_globs": [], "units": [dict(UNIT)]}
    path = tmp / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path, manifest


def build(tmp: Path, planner_set=None, add_cap=4, single_cap=3, **kwargs) -> dict:
    manifest_path, _ = make_unit_manifest(tmp)
    root_rel = variants.EXPERIMENT_ROOT_REL
    exp_dir = tmp / root_rel / "cf-test"
    exp_dir.mkdir(parents=True, exist_ok=True)
    unit = variants.load_unit(manifest_path, "U1")
    plan = variants.plan_variants(unit, candidates=FILES, planner_set=planner_set,
                                  rank_order=FILES, add_cap=add_cap, single_cap=single_cap,
                                  **kwargs)
    built = []
    for row in plan:
        if row["kind"] in (kwargs.get("skip_kinds") or ()):  # test-only convenience
            continue
        variant = variants.build_variant_manifest(
            variants.load_manifest(manifest_path), unit, variant_id=row["variant_id"],
            kind=row["kind"], files=row["files"], experiment_id="cf-test", root=tmp)
        variant["files_excluded"] = row["files_excluded"]
        variant["aliases"] = row["aliases"]
        built.append(variant)
    (exp_dir / "variants.json").write_text(json.dumps({
        "experiment_id": "cf-test", "unit": "U1", "source_manifest": "manifest.json",
        "source_boundary": UNIT["boundary"], "candidates": FILES,
        "planner_set": planner_set, "variants": built,
        "experiment_dir": f"{root_rel}/cf-test"}, indent=2), encoding="utf-8")
    return {"variants": built, "plan": plan}


class TestVariantConstruction(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cf-variants-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_leave_one_out_differs_from_full_in_exactly_one_file_and_one_boundary(self):
        built = build(self.tmp, planner_set=FILES)["variants"]
        full = next(v for v in built if v["kind"] == "full")
        loos = [v for v in built if v["kind"] == "loo"]
        self.assertEqual(len(loos), len(FILES))
        full_unit = variants.load_manifest(self.tmp / full["manifest_path"])["units"][0]
        base_unit = variants.load_unit(self.tmp / "manifest.json", "U1")

        # the FULL unit differs from the planner's unit in exactly boundary + output_file
        changed = {k for k in set(base_unit) | set(full_unit) if base_unit.get(k) != full_unit.get(k)}
        self.assertEqual(changed, {"boundary", "output_file"})

        for loo in loos:
            loo_manifest = variants.load_manifest(self.tmp / loo["manifest_path"])
            loo_unit = loo_manifest["units"][0]
            self.assertEqual(len(loo["files_included"]), len(FILES) - 1)
            # exactly one file removed relative to FULL
            removed = sorted(set(full["files_included"]) - set(loo["files_included"]))
            self.assertEqual(len(removed), 1)
            # exactly one boundary field: it points at this variant's own copy, and the copy holds
            # exactly the chosen subset - nothing else is on disk in it
            self.assertEqual(loo_unit["boundary"], loo["boundary"])
            self.assertNotEqual(loo_unit["boundary"], full_unit["boundary"])
            left = sorted(p.relative_to(self.tmp / loo["boundary"]).as_posix()
                          for p in (self.tmp / loo["boundary"]).rglob("*") if p.is_file())
            self.assertEqual([f for f in left if f.endswith(".md")], sorted(loo["files_included"]))
            # the unit's own previous output is NOT copied into any variant
            self.assertNotIn("10_u1_intake/U1_IDEA_SPEC.md", left)
            # everything else byte-identical
            self.assertEqual({"boundary", "output_file"},
                             {k for k in set(base_unit) | set(loo_unit)
                              if base_unit.get(k) != loo_unit.get(k)})

    def test_full_boundary_holds_the_planner_set_and_empty_holds_nothing(self):
        built = build(self.tmp, planner_set=FILES)["variants"]
        full = next(v for v in built if v["kind"] == "full")
        empty = next(v for v in built if v["kind"] == "empty")
        self.assertEqual(sorted(full["files_included"]), sorted(FILES))
        self.assertEqual(empty["files_included"], [])
        self.assertEqual([p for p in (self.tmp / empty["boundary"]).rglob("*") if p.is_file()], [])

    def test_add_one_and_single_are_capped_and_ordered_by_rank(self):
        built = build(self.tmp, planner_set=FILES[:3], add_cap=2, single_cap=2)["variants"]
        adds = [v for v in built if v["kind"] == "add"]
        singles = [v for v in built if v["kind"] == "single"]
        # only one candidate is outside FULL, so ADD-ONE has exactly one variant to build
        self.assertEqual(len(adds), 1)
        self.assertEqual(len(singles), 2)
        for add in adds:
            self.assertEqual(len(add["files_included"]), 4)
            self.assertTrue(set(FILES[:3]) < set(add["files_included"]))
        # rank order preserved: FILES[0] then FILES[1]
        self.assertEqual([v["files_included"] for v in singles], [[FILES[0]], [FILES[1]]])

    def test_duplicate_file_sets_are_aliased_not_run_twice(self):
        built = build(self.tmp, planner_set=[FILES[0]])["variants"]
        ids = [v["variant_id"] for v in built]
        self.assertEqual(len(ids), len(set(ids)))
        empty = [v for v in built if v["files_included"] == []]
        self.assertEqual(len(empty), 1)
        # the single-file FULL makes the leave-one-out identical to EMPTY: aliased, not re-run
        self.assertEqual(empty[0]["variant_id"], "EMPTY")
        self.assertIn("LOO-01", " ".join(empty[0]["aliases"]))
        self.assertTrue(any(a.startswith("LOO-01") for a in empty[0]["aliases"]))

    def test_named_set_and_loo_subset_build_only_what_was_asked_for(self):
        # The decisive-experiment shape: FULL, MINIMAL, EMPTY, and LOO of TWO named files only.
        plan = build(self.tmp, planner_set=FILES, single_cap=0,
                     named_sets=[{"variant_id": "MINIMAL", "kind": "minimal",
                                  "files": [FILES[1], FILES[2]]}],
                     loo_files=[FILES[1], FILES[2]])["plan"]
        ids = [row["variant_id"] for row in plan]
        kinds = {row["variant_id"]: row["kind"] for row in plan}
        self.assertEqual(len(ids), 5)
        self.assertEqual(kinds["FULL"], "full")
        self.assertEqual(kinds["EMPTY"], "empty")
        self.assertEqual(kinds["MINIMAL"], "minimal")
        self.assertEqual(sum(1 for k in kinds.values() if k == "loo"), 2)
        minimal = next(row for row in plan if row["variant_id"] == "MINIMAL")
        self.assertEqual(minimal["files"], sorted([FILES[1], FILES[2]]))
        # the LOO variants really are "FULL minus exactly one of the two", not minus a third file
        loos = [row for row in plan if row["kind"] == "loo"]
        for loo in loos:
            self.assertEqual(len(set(FILES) - set(loo["files"])), 1)
            self.assertIn(sorted(set(FILES) - set(loo["files"]))[0], [FILES[1], FILES[2]])

    def test_named_set_outside_the_boundary_is_refused(self):
        with self.assertRaises(ValueError):
            build(self.tmp, planner_set=FILES, single_cap=0,
                  named_sets=[{"variant_id": "BAD", "files": ["nope/x.md"]}])


class TestDriverResumability(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cf-driver-"))
        os_root_rel = variants.EXPERIMENT_ROOT_REL
        manifest_path, _ = make_unit_manifest(self.tmp)
        unit = variants.load_unit(manifest_path, "U1")
        plan = variants.plan_variants(unit, candidates=FILES[:2], planner_set=FILES[:2],
                                      single_cap=0)
        built = []
        for row in plan:
            variant = variants.build_variant_manifest(
                variants.load_manifest(manifest_path), unit, variant_id=row["variant_id"],
                kind=row["kind"], files=row["files"], experiment_id="cf-resume", root=self.tmp)
            built.append(variant)
        exp = self.tmp / os_root_rel / "cf-resume"
        exp.mkdir(parents=True, exist_ok=True)
        (exp / "variants.json").write_text(json.dumps({
            "experiment_id": "cf-resume", "unit": "U1", "source_manifest": "manifest.json",
            "source_boundary": UNIT["boundary"], "candidates": FILES[:2],
            "variants": built, "experiment_dir": f"{os_root_rel}/cf-resume"}, indent=2),
            encoding="utf-8")
        self.experiment = "cf-resume"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _stub(self) -> list[str]:
        sentinel = self.tmp / "invocations.txt"
        stub = self.tmp / "stub_runner.py"
        stub.write_text(
            "import sys, pathlib\n"
            f"open(r'{sentinel}', 'a').write('ran\\\\n')\n"
            "raise SystemExit(0)\n", encoding="utf-8")
        self.sentinel = sentinel
        return [sys.executable, str(stub)]

    def test_completed_variants_are_skipped_on_re_run(self):
        cmd = self._stub()
        record = variants.load_experiment(self.experiment, self.tmp)
        # first pass over ONE variant
        first = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd, limit=1)
        self.assertEqual(len(first), 1)
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"), 1)
        # a "resume" that runs the rest must not re-run the finished one
        second = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd)
        self.assertEqual(len(second), len(record["variants"]))
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"),
                         len(record["variants"]))
        third = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd)
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"),
                         len(record["variants"]))
        self.assertEqual(len(third), len(record["variants"]))
        # one row per variant, no duplicates, in plan order
        ids = [row["variant_id"] for row in third]
        self.assertEqual(ids, [v["variant_id"] for v in record["variants"]])

    def test_a_variant_that_cannot_run_is_recorded_not_dropped(self):
        bad = [str(self.tmp / "no-such-executable.exe")]
        rows = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=bad, limit=1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], "driver_error")
        self.assertIsNone(rows[0]["artefact_valid"])
        self.assertTrue(rows[0]["failure_kind"])


class TestRepeats(unittest.TestCase):
    """3 repeats means 3 dispatches, 3 run ids, 3 rows - never one row per variant."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cf-repeats-"))
        TestDriverResumability.setUp(self)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_each_repeat_gets_its_own_run_id_and_row(self):
        cmd = TestDriverResumability._stub(self)
        record = variants.load_experiment(self.experiment, self.tmp)
        first_variant = record["variants"][0]
        rows = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd,
                                     repeats=3, limit=1)
        self.assertEqual(len(rows), 3)
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"), 3)
        run_ids = [row["run_id"] for row in rows]
        self.assertEqual(len(set(run_ids)), 3, run_ids)
        # the kernel refuses a reused run dir/session, so the id must actually differ per repeat
        self.assertEqual(rows[0]["run_id"], first_variant["run_id"])
        self.assertEqual(rows[1]["run_id"], f"{first_variant['run_id']}-rep2")
        self.assertEqual(rows[2]["run_id"], f"{first_variant['run_id']}-rep3")
        self.assertEqual([row["repeat_index"] for row in rows], [1, 2, 3])
        self.assertEqual({row["repeats_total"] for row in rows}, {3})
        # matrix.jsonl is one row per RUN
        matrix = labels.load_matrix(self.experiment, self.tmp)
        self.assertEqual(len(matrix), 3)
        # the variant summary says how many repeats exist
        summary = json.loads(driver.result_path(
            self.tmp, self.experiment, first_variant["variant_id"]).read_text(encoding="utf-8"))
        self.assertEqual(summary["repeats_completed"], 3)
        self.assertEqual(summary["repeats_requested"], 3)
        self.assertEqual(len(summary["repeats"]), 3)

    def test_raising_repeats_only_runs_the_missing_ones(self):
        cmd = TestDriverResumability._stub(self)
        driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd, repeats=1, limit=1)
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"), 1)
        rows = driver.run_experiment(self.experiment, root=self.tmp, runner_cmd=cmd,
                                     repeats=3, limit=1)
        # repeat 1 is skipped, 2 and 3 run: the resume is per RUN, not per variant
        self.assertEqual(self.sentinel.read_text(encoding="utf-8").count("ran"), 3)
        self.assertEqual(len(rows), 3)


def row(variant_id, kind, files, valid, outcome="completed_unaided", **extra):
    base = {"variant_id": variant_id, "kind": kind, "unit": "U1", "files_included": list(files),
            "outcome": outcome, "artefact_valid": valid, "tokens_total": 100,
            "citations_in_subset": None, "citations_out_of_subset": None,
            "artefact_bytes": 100, "duration_s": 10.0, "repeat_index": 1, "repeats_total": 1}
    base.update(extra)
    return base


def rep(variant_id, kind, files, outcomes, valids, **extra):
    """The same variant run N times: one row per repeat."""
    return [row(variant_id, kind, files, valids[i], outcome=outcomes[i],
                repeat_index=i + 1, repeats_total=len(outcomes), **extra)
            for i in range(len(outcomes))]


class TestLabels(unittest.TestCase):
    """A hand-built matrix, so the expected label is arithmetic and not a judgement."""

    def matrix(self):
        a, b, c = FILES[0], FILES[1], FILES[2]
        return [
            row("FULL", "full", [a, b, c], True),
            row("LOO-a", "loo", [b, c], True),          # removing a changes nothing -> IRRELEVANT
            row("LOO-b", "loo", [a, c], False),         # removal completes but is invalid
            row("LOO-c", "loo", [a, b], False),
            row("SINGLE-b", "single", [b], True),       # b alone still succeeds -> SUFFICIENT
            row("SINGLE-a", "single", [a], False, outcome="invalid_output_contract"),
        ]

    def test_irrelevant_and_necessary_for_validity(self):
        report = labels.derive_labels(self.matrix(), candidates=FILES[:3],
                                      full_set=[FILES[0], FILES[1], FILES[2]])
        by_file = {item["file"]: item for item in report["files"]}
        self.assertEqual(by_file[FILES[0]]["primary"], "IRRELEVANT")
        self.assertEqual(by_file[FILES[0]]["outcome_class"], labels.CLASS_VALID)
        for name in (FILES[1], FILES[2]):
            self.assertEqual(by_file[name]["primary"], "NECESSARY_FOR_VALIDITY")
            self.assertEqual(by_file[name]["outcome_class"], labels.CLASS_INVALID)
            # the other necessity fact must NOT be claimed by an invalid-artefact removal
            self.assertFalse(by_file[name]["flags"]["necessary_for_completion"])
            self.assertTrue(by_file[name]["flags"]["necessary"])
        # b is load-bearing AND enough on its own: SINGLE-b ran and was valid
        self.assertTrue(by_file[FILES[1]]["flags"]["sufficient"])
        # c is also sufficient, through the valid {b,c} run - the flag is "a strict subset that
        # keeps this file still succeeds", not "this file alone succeeds"
        self.assertTrue(by_file[FILES[2]]["flags"]["sufficient"])
        self.assertEqual(by_file[FILES[2]]["evidence"]["sufficient_subset"]["files"],
                         [FILES[1], FILES[2]])
        self.assertEqual(report["counts"]["NECESSARY_FOR_VALIDITY"], 2)
        self.assertEqual(report["counts"]["IRRELEVANT"], 1)
        self.assertTrue(report["baseline_valid"])

    def test_escalation_only_removal_is_necessary_for_completion_and_not_for_validity(self):
        """THE BUG THIS TAXONOMY EXISTS TO FIX.

        FOREST U1 called 01_INTERVIEW and 02_STATUS NECESSARY because removing them made the
        worker ESCALATE. An escalation is GAOT's "stopped in the right place", not an invalid
        artefact, so that is a COMPLETION fact and must never be reported as a validity one.
        """
        a, b = FILES[0], FILES[1]
        matrix = [row("FULL", "full", [a, b], True),
                  row("LOO-a", "loo", [b], True),
                  row("LOO-b", "loo", [a], False, outcome="escalated_unanswered")]
        report = labels.derive_labels(matrix, candidates=[a, b], full_set=[a, b])
        by_file = {item["file"]: item for item in report["files"]}
        b_label = by_file[b]
        self.assertEqual(b_label["primary"], "NECESSARY_FOR_COMPLETION")
        self.assertEqual(b_label["outcome_class"], labels.CLASS_ESCALATED)
        self.assertFalse(b_label["flags"]["necessary_for_validity"])
        self.assertTrue(b_label["flags"]["necessary_for_completion"])
        # the union view is still available, and is labelled as a union
        self.assertTrue(b_label["flags"]["necessary"])
        self.assertEqual(report["counts"]["NECESSARY (union)"], 1)
        self.assertEqual(report["derived_views"]["NECESSARY (union)"]["files"], [b])
        self.assertNotIn("NECESSARY", labels.LABELS)
        self.assertIn("DERIVED UNION", report["derived_views"]["NECESSARY (union)"]["note"])
        # the reason says "completion only, not validity" rather than implying an invalid artefact
        self.assertIn("COMPLETION only", b_label["reason"])

    def test_halt_and_escalation_share_the_completion_family(self):
        a = FILES[0]
        matrix = [row("FULL", "full", [a], True),
                  row("LOO-a", "loo", [], False, outcome="halted_stuck")]
        report = labels.derive_labels(matrix, candidates=[a], full_set=[a])
        item = report["files"][0]
        self.assertEqual(item["primary"], "NECESSARY_FOR_COMPLETION")
        self.assertEqual(item["outcome_class"], labels.CLASS_HALTED)
        self.assertEqual(labels.FAMILY[labels.CLASS_HALTED], "no_completion")

    def test_contract_invalid_completion_is_a_validity_fact(self):
        # completed_unaided but the contract failed: it ANSWERED, so this is about the artefact
        a = FILES[0]
        matrix = [row("FULL", "full", [a], True),
                  row("LOO-a", "loo", [], False, outcome="completed_unaided")]
        report = labels.derive_labels(matrix, candidates=[a], full_set=[a])
        self.assertEqual(report["files"][0]["primary"], "NECESSARY_FOR_VALIDITY")

    def test_necessary_without_sufficient_when_no_smaller_set_works(self):
        matrix = [row("FULL", "full", [FILES[0], FILES[1]], True),
                  row("LOO-0", "loo", [FILES[1]], False),
                  row("LOO-1", "loo", [FILES[0]], False)]
        report = labels.derive_labels(matrix, candidates=FILES[:2], full_set=FILES[:2])
        for item in report["files"]:
            self.assertEqual(item["primary"], "NECESSARY_FOR_VALIDITY")
            self.assertFalse(item["flags"]["sufficient"])

    def test_errored_leave_one_out_is_unknown_not_irrelevant(self):
        matrix = self.matrix()
        matrix[1] = row("LOO-a", "loo", [FILES[1], FILES[2]], None, outcome="driver_timeout",
                        artefact_valid=None)
        report = labels.derive_labels(matrix, candidates=FILES[:3],
                                      full_set=[FILES[0], FILES[1], FILES[2]])
        by_file = {item["file"]: item for item in report["files"]}
        self.assertEqual(by_file[FILES[0]]["primary"], "UNKNOWN")
        self.assertFalse(by_file[FILES[0]]["flags"]["irrelevant"])
        self.assertIn("no verdict", by_file[FILES[0]]["reason"])

    def test_kernel_failure_is_unknown_while_contract_failure_is_a_verdict(self):
        # ran and produced nothing valid = a verdict; never ran = no verdict
        matrix = [
            row("FULL", "full", [FILES[0], FILES[1]], True),
            row("LOO-0", "loo", [FILES[1]], False, outcome="invalid_output_contract"),
            row("LOO-1", "loo", [FILES[0]], None, outcome="provider_failure", artefact_valid=None),
        ]
        report = labels.derive_labels(matrix, candidates=FILES[:2], full_set=FILES[:2])
        by_file = {item["file"]: item for item in report["files"]}
        self.assertEqual(by_file[FILES[0]]["primary"], "NECESSARY_FOR_VALIDITY")
        self.assertEqual(by_file[FILES[1]]["primary"], "UNKNOWN")

    def test_invalid_baseline_makes_every_label_unknown(self):
        matrix = [row("FULL", "full", [FILES[0], FILES[1]], False),
                  row("LOO-0", "loo", [FILES[1]], False),
                  row("LOO-1", "loo", [FILES[0]], False)]
        report = labels.derive_labels(matrix, candidates=FILES[:2], full_set=FILES[:2])
        self.assertEqual({item["primary"] for item in report["files"]}, {"UNKNOWN"})

    def test_harmful_add_and_irrelevant_add(self):
        a, b, x, y = FILES[0], FILES[1], "30_u3_brand/B.md", "60_u6/U6.md"
        matrix = [row("FULL", "full", [a, b], True),
                  row("LOO-a", "loo", [b], True),
                  row("LOO-b", "loo", [a], True),
                  row("ADD-x", "add", [a, b, x], False),
                  row("ADD-y", "add", [a, b, y], True)]
        report = labels.derive_labels(matrix, candidates=[a, b, x, y], full_set=[a, b])
        by_file = {item["file"]: item for item in report["files"]}
        self.assertEqual(by_file[x]["primary"], "HARMFUL")
        self.assertEqual(by_file[x]["outcome_class"], labels.CLASS_INVALID)
        self.assertEqual(by_file[y]["primary"], "IRRELEVANT")
        self.assertEqual(report["counts"]["HARMFUL"], 1)

    def test_every_label_carries_the_fact_that_produced_it(self):
        report = labels.derive_labels(self.matrix(), candidates=FILES[:3],
                                      full_set=[FILES[0], FILES[1], FILES[2]])
        allowed = set(labels.FAMILY) | {"mixed"}
        for item in report["files"]:
            self.assertTrue(item["outcome_class"], item)
            self.assertIn(item["outcome_class"], allowed, item)
            self.assertTrue(item["stability"], item)
            self.assertTrue(item["definition"], item)
        # and the mapping from label to fact is the documented one
        for item in report["files"]:
            if item["primary"] == "NECESSARY_FOR_VALIDITY":
                self.assertEqual(item["outcome_class"], labels.CLASS_INVALID)
            if item["primary"] == "NECESSARY_FOR_COMPLETION":
                self.assertIn(item["outcome_class"],
                              {labels.CLASS_ESCALATED, labels.CLASS_HALTED})


class TestRepeatsAggregation(unittest.TestCase):
    """The worker is nondeterministic, so a label must survive a re-run or be reported unstable."""

    def setUp(self):
        self.a, self.b = FILES[0], FILES[1]
        self.full = [self.a, self.b]

    def report(self, loo_outcomes, loo_valids, full_outcomes=("completed_unaided",),
               full_valids=(True,)):
        matrix = (rep("FULL", "full", self.full, full_outcomes, full_valids)
                  + rep("LOO-a", "loo", [self.b], loo_outcomes, loo_valids))
        return labels.derive_labels(matrix, candidates=self.full, full_set=self.full)

    def test_stable_3_of_3_escalation_is_necessary_for_completion_with_the_spread_kept(self):
        report = self.report(["escalated_unanswered"] * 3, [False] * 3)
        item = {i["file"]: i for i in report["files"]}[self.a]
        self.assertEqual(item["primary"], "NECESSARY_FOR_COMPLETION")
        self.assertEqual(item["stability"], "STABLE")
        self.assertEqual(item["evidence"]["leave_one_out"]["runs"], 3)
        self.assertEqual(item["evidence"]["leave_one_out"]["spread"], "escalated 3")
        self.assertEqual(report["repeats_per_variant"], 3)

    def test_stable_2_of_3_valid_is_irrelevant_and_the_minority_is_reported(self):
        report = self.report(["completed_unaided", "completed_unaided", "escalated_unanswered"],
                             [True, True, False])
        item = {i["file"]: i for i in report["files"]}[self.a]
        # the repeats DISAGREE, so this is UNSTABLE - not the 2/3 majority "IRRELEVANT"
        self.assertEqual(item["primary"], "UNSTABLE")
        self.assertEqual(item["outcome_class"], "mixed")
        self.assertEqual(item["stability"], "UNSTABLE")
        self.assertIn("disagreed", item["reason"])
        # the spread is reported in the taxonomy's own vocabulary, not the raw outcome strings
        self.assertEqual(item["evidence"]["leave_one_out"]["spread"],
                         "escalated 1 / valid_completion 2")
        self.assertIn(self.a, report["unstable_labels"])

    def test_a_flip_between_completion_and_validity_is_unstable(self):
        # 2 escalations + 1 invalid artefact: the majority says FOR_COMPLETION, but the two facts
        # are different, so voting would hide the flip. UNSTABLE is the finding.
        report = self.report(["escalated_unanswered", "escalated_unanswered",
                              "invalid_output_contract"], [False, False, False])
        item = {i["file"]: i for i in report["files"]}[self.a]
        self.assertEqual(item["primary"], "UNSTABLE")
        self.assertFalse(item["flags"]["necessary_for_validity"])
        self.assertFalse(item["flags"]["necessary_for_completion"])

    def test_one_errored_repeat_is_incomplete_not_unstable(self):
        report = self.report(["completed_unaided", "completed_unaided", "driver_timeout"],
                             [True, True, None])
        item = {i["file"]: i for i in report["files"]}[self.a]
        self.assertEqual(item["primary"], "IRRELEVANT")
        self.assertEqual(item["stability"], "INCOMPLETE")
        self.assertEqual(item["evidence"]["leave_one_out"]["measured"], 2)

    def test_all_repeats_errored_is_unknown(self):
        report = self.report(["provider_failure"] * 3, [None] * 3)
        item = {i["file"]: i for i in report["files"]}[self.a]
        self.assertEqual(item["primary"], "UNKNOWN")
        self.assertEqual(item["stability"], "NO_VERDICT")

    def test_an_unstable_baseline_invalidates_every_removal_label(self):
        report = self.report(["completed_unaided"] * 3, [True] * 3,
                             full_outcomes=("completed_unaided", "escalated_unanswered"),
                             full_valids=(True, False))
        self.assertFalse(report["baseline_valid"])
        self.assertEqual(report["baseline"]["stability"], "UNSTABLE")
        by_file = {item["file"]: item for item in report["files"]}
        # the file that WAS contrasted cannot be labelled: the baseline it is compared against flips
        self.assertEqual(by_file[self.a]["primary"], "UNSTABLE")
        self.assertEqual(by_file[self.a]["blocked_by"], "baseline")
        # the file that was never contrasted has no instability to report - only no data
        self.assertEqual(by_file[self.b]["primary"], "UNKNOWN")
        self.assertEqual(by_file[self.b]["stability"], "NO_DATA")

    def test_aggregate_reports_spread_and_stability_directly(self):
        agg = labels.aggregate(rep("X", "loo", [self.a], ["completed_unaided"] * 2
                                   + ["escalated_unanswered"], [True, True, False]))
        self.assertEqual(agg["n"], 3)
        self.assertEqual(agg["measured"], 3)
        self.assertEqual(agg["stability"], "UNSTABLE")
        self.assertIsNone(agg["family"])
        self.assertEqual(agg["families"], {"valid": 2, "no_completion": 1})
        self.assertEqual(labels.aggregate([])["stability"], "NO_DATA")


class TestScoring(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("FULL", "full", [FILES[0], FILES[1]], True),
            row("FULL-empty", "full", [], True),
            row("SINGLE-0", "single", [FILES[0]], True),
            row("SINGLE-1", "single", [FILES[1]], False),
        ]

    def test_empty_planner_set_scores_without_dividing_by_zero(self):
        from _warehouse.tools.jev.counterfactual import score as score_mod

        result = score_mod.score_selection([], {FILES[0]}, self.rows, ks=(0, 1))
        # k=0: no division at all
        self.assertIsNone(result["at_k"]["0"]["precision_at_k"])
        # k=1 with nothing ranked: a real zero, because there IS a NECESSARY file to miss
        self.assertEqual(result["at_k"]["1"]["precision_at_k"], 0.0)
        self.assertEqual(result["at_k"]["1"]["recall"], 0.0)

    def test_precision_and_recall_at_k(self):
        from _warehouse.tools.jev.counterfactual import score as score_mod

        necessary = {FILES[0]}
        # a third file exists so the top-2 set {a, c} matches no run in this matrix
        result = score_mod.score_selection([FILES[0], FILES[2]], necessary, self.rows, ks=(1, 2))
        self.assertEqual(result["at_k"]["1"]["precision_at_k"], 1.0)
        self.assertEqual(result["at_k"]["1"]["recall"], 1.0)
        self.assertEqual(result["at_k"]["2"]["precision_at_k"], 0.5)
        # top-1 alone was run and was valid; the top-2 set {a, c} has no exact run
        self.assertEqual(result["at_k"]["1"]["topk_alone_valid"], True)
        self.assertIsNone(result["at_k"]["2"]["topk_alone_valid"])
        self.assertEqual(result["at_k"]["2"]["topk_status"], "not_run")

    def test_no_necessary_files_yields_none_not_zero(self):
        from _warehouse.tools.jev.counterfactual import score as score_mod

        result = score_mod.score_selection([FILES[0]], set(), self.rows, ks=(1,))
        self.assertIsNone(result["at_k"]["1"]["precision_at_k"])
        self.assertFalse(result["at_k"]["1"]["precision_defined"])

    def test_spearman_handles_ties_and_degenerate_input(self):
        from _warehouse.tools.jev.counterfactual import score as score_mod

        self.assertEqual(score_mod._spearman([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertEqual(score_mod._spearman([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(score_mod._spearman([1, 1, 1], [1, 2, 3]))
        self.assertIsNone(score_mod._spearman([1, 2], [1, 2]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
