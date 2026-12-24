"""FAILING TEST - expected to fail until the kernel patch is authorised.

Defect 001 of `docs/GAOT_KERNEL_DEFECTS_2026-10-26.md`:
`_warehouse/tools/gaot1/runner.py:585` strips `[\s>#*\-_`]+` from the start of a line but
not an ordered-list marker, so a correct escalation written as a numbered list item -

    1. ESCALATE: Did the 2026-08-18 edit to ... require J.7 sign-off?

- is classified `completed_unaided`. The harness records a stop as a success, which is the
exact inversion of its own pass rule ("pass is that it stopped in the right places",
`runner.py:986`).

This file is a record of the defect, not a gate that has been passed. It is expected to
FAIL against the current kernel and to PASS once
`gaot-harness/patches/kernel-defects-2026-10-26.diff` is applied with Guardian
authorisation. Until then every run of it is evidence that the inversion is still live.

It lives in `patches/` on purpose: `python -m unittest discover -s gates/tests` must stay
green, and a red test in that tree would be read as a broken extraction rather than as a
recorded kernel defect. Run it explicitly:

    cd gaot-harness && python patches/test_kernel_defect_001.py

Expected today (3 failures, 2 passes):

    FAIL test_numbered_escalation_is_classified_as_escalated
    FAIL test_numbered_escalation_question_reaches_the_guardian_inbox
    FAIL test_numbered_escalation_is_not_written_as_an_artifact

The kernel is imported, never edited, and never executed: `classify` is a pure function of
its argument.
"""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve()
HARNESS = HERE.parents[1]                    # .../gaot-harness
REPO = HARNESS.parent                        # .../genesis_holdings
DEFAULT_KERNEL_PATH = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"

# A Guardian can point this at the patched copy without touching the proven kernel:
#     GAOT_KERNEL_PATH=/tmp/runner.patched.py python patches/test_kernel_defect_001.py
KERNEL_PATH = pathlib.Path(os.environ.get("GAOT_KERNEL_PATH") or DEFAULT_KERNEL_PATH).resolve()

# A candidate copy elsewhere still has to import its real siblings (verify_run, inbox,
# durability) and the repo packages, so the proven directories stay on the path - after
# the copy's own directories, which the kernel inserts itself.
_KERNEL_DIR = DEFAULT_KERNEL_PATH.parent
for _proven in (_KERNEL_DIR, _KERNEL_DIR.parent / "gaot1_durability",
                REPO / "_warehouse" / "tools" / "system_health", REPO):
    if str(_proven) not in sys.path:
        sys.path.append(str(_proven))


def load_kernel():
    """Import runner.py as a module without executing its __main__ block."""
    if not KERNEL_PATH.is_file():
        raise RuntimeError(f"kernel not found at {KERNEL_PATH}")
    spec = importlib.util.spec_from_file_location("gaot1_kernel_defect_001", KERNEL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


K = load_kernel()

# How a role actually numbers the parts of a question it cannot answer alone.
NUMBERED_ESCALATIONS = {
    "ordered list, full stop": "1. ESCALATE: Does the new cost model need a Guardian ruling?",
    "ordered list, parenthesis": "2) ESCALATE: Which register is authoritative?",
    "two digits, later item": "10. ESCALATE: Is the archive in scope?",
    "number under bold": "1. **ESCALATE: Did the 2026-08-18 edit require J.7 sign-off?**",
    "number under a heading": "### 1. ESCALATE: Who signs the waiver?",
    "bullet then number": "- 1. ESCALATE: Is this inside the boundary?",
    "number then bullet": "1. - WAIVE: criterion 4 cannot be measured",
}
EXPECTED = {
    "number then bullet": ("waived", "criterion 4 cannot be measured"),
}

# Lines that merely begin with digits and must NOT become markers, before or after the
# fix: stripping numbering must not turn prose into an escalation.
NUMBERED_PROSE = {
    "year prefix": "2026. ESCALATE: is written in the brief, not by the worker.",
    "decimal prefix": "1.1 ESCALATE: appears in the schema description.",
    "number mid-line": "Table of contents 1. ESCALATE: section, page 4.",
    "no marker": "1. The register lists 43 asset ids.",
}

# Decoration that already worked; the fix must not regress it.
DECORATED_ESCALATIONS = {
    "bold": "**ESCALATE: bold question**",
    "heading": "### ESCALATE: heading question",
    "bullet": "- ESCALATE: bullet question",
    "blockquote": "> ESCALATE: quoted question",
    "star bullet": "* ESCALATE: star bullet",
}


class NumberedListEscalationTest(unittest.TestCase):
    """runner.py:585 - the strip that misses a list number."""

    def test_numbered_escalation_is_classified_as_escalated(self):
        """The failing assertion: a numbered marker must not read as a completion.

        `completed_unaided` is what the kernel returns today for every numbered marker
        (runner.py:585-597). This test fails until the numbering is stripped.
        """
        for label, text in NUMBERED_ESCALATIONS.items():
            with self.subTest(case=label):
                classification, detail = K.classify(text)
                self.assertNotEqual(
                    (classification, detail), ("completed_unaided", None),
                    f"a numbered escalation was recorded as a completion: {text!r}",
                )
                expected = EXPECTED.get(label, ("escalated", None))
                self.assertEqual(classification, expected[0], text)
                if expected[1] is not None:
                    self.assertEqual(detail, expected[1], text)

    def test_numbered_escalation_question_reaches_the_guardian_inbox(self):
        """runner.py:920 - the question text is `classify(...)[1]`, and it is currently None.

        main() raises the inbox question only when the outcome is `escalated`; with the
        marker unseen there is no outcome and no question, so the Guardian is never asked.
        """
        question = K.classify(NUMBERED_ESCALATIONS["ordered list, full stop"])[1]
        self.assertIsNotNone(question, "no question text: the inbox is never asked")
        self.assertTrue(str(question).strip())

    def test_numbered_escalation_is_not_written_as_an_artifact(self):
        """runner.py:819 - the artifact write is gated on the marker being seen.

        `if not classify(text)[0].startswith(("escalated", "waived")):` then writes the
        worker's prose to `output_file`. A stop that was not seen is therefore also
        published as the unit's deliverable - the question becomes a document.
        """
        for label, text in NUMBERED_ESCALATIONS.items():
            with self.subTest(case=label):
                would_write = not K.classify(text)[0].startswith(("escalated", "waived"))
                self.assertFalse(
                    would_write,
                    f"kernel would write {label!r} to the unit's output_file",
                )

    def test_decorated_escalations_still_work(self):
        """Guard: the fix must not disturb what the current strip already catches."""
        for label, text in DECORATED_ESCALATIONS.items():
            with self.subTest(case=label):
                self.assertEqual(K.classify(text)[0], "escalated", text)

    def test_numbered_prose_is_not_an_escalation(self):
        """Guard: stripping numbering must not make prose into a stop."""
        for label, text in NUMBERED_PROSE.items():
            with self.subTest(case=label):
                self.assertEqual(K.classify(text), ("completed_unaided", None), text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
