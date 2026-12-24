from __future__ import annotations

import json
import unittest
from unittest.mock import patch

import hermes_run


class ModelSelectionTests(unittest.TestCase):
    def test_defaults_to_v41_flash(self) -> None:
        self.assertEqual(hermes_run.normalize_model_id(None), "deepseek-v4.1-flash")

    def test_migrates_retired_aliases(self) -> None:
        self.assertEqual(
            hermes_run.normalize_model_id("deepseek-v4-flash"), "deepseek-v4.1-flash"
        )
        self.assertEqual(
            hermes_run.normalize_model_id("deepseek-v4-flash:cloud"), "deepseek-v4.1-flash"
        )

    def test_preserves_explicit_alternative_model(self) -> None:
        self.assertEqual(hermes_run.normalize_model_id("kimi-k3-provider-id"), "kimi-k3-provider-id")


class FakeResponse:
    def __init__(self, body: dict) -> None:
        self.body = body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.body).encode("utf-8")


class HermesRunTests(unittest.TestCase):
    def test_requests_final_output_mode_and_records_completion_metadata(self) -> None:
        body = {
            "choices": [{"message": {"content": "WORKER_OK", "reasoning": "hidden"}, "finish_reason": "stop"}],
            "usage": {"completion_tokens": 9},
        }
        with patch.object(hermes_run, "KEY", "test"), patch(
            "hermes_run.urllib.request.urlopen", return_value=FakeResponse(body)
        ) as request:
            self.assertEqual(
                hermes_run._run_backend("task", "https://ollama.com/v1/chat/completions", "model", 8000),
                "WORKER_OK",
            )
        payload = json.loads(request.call_args.args[0].data)
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertEqual(payload["max_tokens"], 8000)
        self.assertEqual(hermes_run.last_call_receipt()["finish_reason"], "stop")

    def test_empty_content_reports_finish_reason_and_usage(self) -> None:
        body = {
            "choices": [{"message": {"content": "", "reasoning": "hidden"}, "finish_reason": "length"}],
            "usage": {"completion_tokens": 4000},
        }
        with patch.object(hermes_run, "KEY", "test"), patch(
            "hermes_run.urllib.request.urlopen", return_value=FakeResponse(body)
        ), self.assertRaisesRegex(RuntimeError, "finish_reason='length'"):
            hermes_run._run_backend("task", "https://ollama.com/v1/chat/completions", "model", 4000)
        receipt = hermes_run.last_call_receipt()
        self.assertEqual(receipt["finish_reason"], "length")
        self.assertEqual(receipt["usage"]["completion_tokens"], 4000)


if __name__ == "__main__":
    unittest.main()
