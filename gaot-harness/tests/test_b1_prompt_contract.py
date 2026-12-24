"""B1 — the unit prompt must not contradict the output contract the worker is judged against.

Measured on WU-CLOSURE-PROOF: the task opens "Return only the following markdown receipt and
nothing else ... Do not add any other section or sentence", while `build_prompt` appended
"Finish with a short report ...". A worker that obeyed the prompt breached the very
definition of done it was judged against. The prompt now suppresses the closing report
whenever the unit's own task or DoD forbids additions, and carries the exact task text.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve()
REPO = HERE.parents[2]
KERNEL_PATH = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"
MANIFEST = REPO / "_warehouse" / "tools" / "gaot1" / "workunits_operational_closure_proof.json"
GENERIC_MANIFEST = REPO / "_warehouse" / "tools" / "gaot1" / "workunits.json"


def load_kernel():
    spec = importlib.util.spec_from_file_location("gaot1_kernel_b1_prompt", KERNEL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


K = load_kernel()


class B1PromptContract(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MANIFEST.is_file(), f"missing manifest: {MANIFEST}")
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        units = data["units"] if isinstance(data, dict) else data
        self.unit = next(u for u in units if "Return only" in str(u.get("task", "")))

    def test_no_closing_report_is_mandated_when_the_task_forbids_additions(self):
        prompt = K.build_prompt(self.unit)
        self.assertNotIn("Finish with a short report", prompt)
        self.assertIn("Do NOT append a closing report", prompt)

    def test_the_worker_receives_the_exact_task_text_it_is_judged_against(self):
        prompt = K.build_prompt(self.unit)
        self.assertIn(self.unit["task"], prompt)
        for crit in self.unit.get("definition_of_done", []):
            self.assertIn(crit, prompt)

    def test_the_exact_output_is_shown_verbatim_to_the_worker(self):
        proof = next(u for u in json.loads(MANIFEST.read_text(encoding="utf-8"))["units"]
                     if u.get("exact_output"))
        prompt = K.build_prompt(proof)
        self.assertIn("<<<EXACT_OUTPUT", prompt)
        self.assertIn(proof["exact_output"], prompt)

    def test_a_unit_without_a_shape_restriction_still_gets_the_closing_report(self):
        if not GENERIC_MANIFEST.is_file():
            self.skipTest("generic workunits manifest not present")
        data = json.loads(GENERIC_MANIFEST.read_text(encoding="utf-8"))
        units = data["units"] if isinstance(data, dict) else data
        unit = None
        for candidate in units:
            restriction, _cap = K._report_breaks_dod(candidate)
            if restriction is None:
                unit = candidate
                break
        if unit is None:
            self.skipTest("no unrestricted unit in generic manifest")
        prompt = K.build_prompt(unit)
        self.assertIn("Finish with a short report", prompt)


if __name__ == "__main__":
    unittest.main()
