"""The producer declaration is copied into the result — so it must be a JSON value.

`_producer()` returned `{"provider": provider.strip(), "model_id": producer.get("model_id")}`
with no coercion: a MagicMock model_id went into `PanelResult.to_dict()` and made
`json.dumps()` raise *while the panel reported decision=pass*. That is the exact
defect class fixed inside `authenticity` on 2026-10-27 — a callable reaching a
JSON field — one layer up, in the module that is supposed to police it.

A declaration the panel cannot serialise is refused before any oracle runs.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import panel  # noqa: E402
from factory.oracle.tests import support  # noqa: E402


class ProducerFieldsAreCoercedOrRefused(unittest.TestCase):
    def test_a_mock_model_id_is_refused_before_any_call(self):
        oracles = support.good_panel()
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PanelRefusal) as caught:
                panel.run_panel(oracles, run_dir,
                                support.ctx(producer={"provider": "deepseek",
                                                      "model_id": MagicMock()}))
        self.assertIn("model_id", str(caught.exception))
        self.assertEqual([o.calls for o in oracles], [0, 0, 0])

    def test_a_callable_model_id_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PanelRefusal):
                panel.run_panel(support.good_panel(), run_dir,
                                support.ctx(producer={"provider": "deepseek",
                                                      "model_id": support.honest_judge}))

    def test_a_numeric_provider_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PanelRefusal) as caught:
                panel.run_panel(support.good_panel(), run_dir,
                                support.ctx(producer={"provider": 7}))
        self.assertIn("provider", str(caught.exception))

    def test_a_mock_provider_is_refused(self):
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PanelRefusal):
                panel.run_panel(support.good_panel(), run_dir,
                                support.ctx(producer={"provider": MagicMock()}))

    def test_an_absent_model_id_is_allowed_for_a_deterministic_producer(self):
        with tempfile.TemporaryDirectory() as run_dir:
            result = panel.run_panel(support.good_panel(), run_dir,
                                     support.ctx(producer={"provider": "deterministic"}))
        self.assertEqual(result.producer["model_id"], "")
        json.dumps(result.to_dict())

    def test_the_result_is_always_json_serialisable(self):
        with tempfile.TemporaryDirectory() as run_dir:
            result = panel.run_panel(support.good_panel(), run_dir, support.ctx())
        payload = json.dumps(result.to_dict())
        self.assertIn("GAOT-PRD-EXEC-20260909-R2", payload)
        self.assertEqual(result.decision, "pass", result.reasons)


if __name__ == "__main__":
    unittest.main()
