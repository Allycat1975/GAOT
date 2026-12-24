"""Spec O-07, the spelling half: judge != producer cannot be defeated by spelling.

The panel compared `provider.strip().lower()` strings, so only an identical
spelling was refused. Every one of the spellings below names the same vendor and
family as the producer and was admitted: the rule held against a copy-paste and
nothing else.

Independence is a property of the *vendor and family*, not of the characters in
the field. So the panel normalises both sides to family keys, and refuses the
panel when a spelling carries no family it recognises: an unrecognised provider
cannot be shown to differ from the producer, and "cannot be shown to differ" is
not "differs".
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import panel  # noqa: E402
from factory.oracle.tests import support  # noqa: E402

#: Every spelling that names DeepSeek. All of these cleared the old comparison
#: against a judge declaring `deepseek`.
PRODUCER_SPELLINGS = (
    "deepseek",
    "deepseek-ai",
    "deepseek-chat",
    "deepseek/deepseek-chat",
    "deepseek_chat",
    "deepseek.ai",
    "DeepSeek-V4",
    "ollama-cloud/deepseek-v4.1-flash",
    "DeepSeek-V4.1-Flash",
)

JUDGE_SPELLINGS = (
    "deepseek",
    "deepseek-ai",
    "deepseek-chat",
    "deepseek/deepseek-chat",
    "deepseek_chat",
    "deepseek.ai",
    "DeepSeek-V4",
    "ollama-cloud/deepseek-v4.1-flash",
)


def producer_panel(judge_provider, judge_name="adversarial"):
    return [
        support.StubOracle("authenticity", "anthropic"),
        support.StubOracle(judge_name, judge_provider),
    ]


class ProducerSpellingIsRefused(unittest.TestCase):
    def test_every_spelling_of_the_producer_family_is_refused(self):
        for spelling in PRODUCER_SPELLINGS:
            with self.subTest(spelling=spelling):
                oracles = producer_panel("deepseek")
                with tempfile.TemporaryDirectory() as run_dir:
                    with self.assertRaises(panel.ProducerIndependenceError) as caught:
                        panel.run_panel(
                            oracles, run_dir,
                            support.ctx(producer={"provider": spelling,
                                                  "model_id": "deepseek-v4.1-flash"}),
                        )
                message = str(caught.exception)
                self.assertIn("deepseek", message.lower())
                self.assertIn("O-07", message)
                self.assertEqual([o.calls for o in oracles], [0, 0],
                                 "an independence violation is a refusal before any call")

    def test_every_spelling_a_judge_could_declare_is_refused(self):
        """The producer here is spelled by its host, the judge by its family."""
        for spelling in JUDGE_SPELLINGS:
            with self.subTest(spelling=spelling):
                oracles = producer_panel(spelling)
                with tempfile.TemporaryDirectory() as run_dir:
                    with self.assertRaises(panel.ProducerIndependenceError):
                        panel.run_panel(
                            oracles, run_dir,
                            support.ctx(producer={"provider": "ollama",
                                                  "model_id": "deepseek-v4.1"}),
                        )
                self.assertEqual([o.calls for o in oracles], [0, 0])


class UnrecognisedSpellingFailsClosed(unittest.TestCase):
    def test_an_unrecognised_producer_provider_is_refused(self):
        oracles = producer_panel("anthropic")
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.ProducerIndependenceError) as caught:
                panel.run_panel(oracles, run_dir,
                                support.ctx(producer={"provider": "quux9-vendor"}))
        self.assertIn("quux9", str(caught.exception))
        self.assertEqual([o.calls for o in oracles], [0, 0])

    def test_an_unrecognised_judge_provider_is_refused(self):
        oracles = producer_panel("acme-inference")
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.ProducerIndependenceError) as caught:
                panel.run_panel(oracles, run_dir, support.ctx())
        self.assertIn("acme-inference", str(caught.exception))
        self.assertEqual([o.calls for o in oracles], [0, 0])

    def test_a_non_string_provider_is_refused(self):
        oracles = producer_panel("anthropic")
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.PanelRefusal):
                panel.run_panel(oracles, run_dir, support.ctx(producer={"provider": 7}))


class FamiliesAreDerivedNotCompared(unittest.TestCase):
    def test_a_provider_spelling_that_embeds_its_model_names_both_families(self):
        families = panel.provider_families("ollama-cloud/deepseek-v4.1-flash")
        self.assertEqual(families, frozenset({"ollama", "deepseek"}))

    def test_two_spellings_of_one_vendor_reduce_to_one_family(self):
        for spelling in PRODUCER_SPELLINGS:
            with self.subTest(spelling=spelling):
                self.assertIn("deepseek", panel.provider_families(spelling))

    def test_different_vendors_stay_different(self):
        self.assertEqual(panel.provider_families("anthropic"), frozenset({"anthropic"}))
        self.assertEqual(panel.provider_families("openai"), frozenset({"openai"}))
        self.assertEqual(panel.provider_families("claude-sonnet-4-5"),
                         frozenset({"anthropic"}))
        self.assertEqual(panel.provider_families("deterministic"),
                         frozenset({"deterministic"}))

    def test_a_different_judge_family_is_still_admitted(self):
        oracles = producer_panel("anthropic")
        with tempfile.TemporaryDirectory() as run_dir:
            result = panel.run_panel(oracles, run_dir, support.ctx())
        self.assertEqual(result.decision, "pass")
        self.assertEqual([o.calls for o in oracles], [1, 1])


if __name__ == "__main__":
    unittest.main()


class TheModelIdIsTheVendorToo(unittest.TestCase):
    """A host is not a vendor: `provider: ollama` serving `deepseek-v4.1` IS DeepSeek.

    The producer side unions the provider with the model id; the judge side read only
    the provider, so a judge proxying the producer's own model through a third-party
    host was admitted while the identical spelling on the producer side was refused.
    Independence is a property of what was served, and on a proxy the model id is how
    the served vendor is named.
    """

    class ProxyJudge:
        name = "correctness"
        oracle_class = "model"

        def __init__(self, provider, model_id):
            self._provider = provider
            self._model_id = model_id
            self.calls = 0

        def declared_model(self):
            return {"provider": self._provider, "model_id": self._model_id}

        def credentials(self):
            return ["repo:read"]

        def run(self, run_dir, context):
            self.calls += 1
            return support.verdict(oracle="correctness", provider=self._provider)

    PRODUCER = {"provider": "deepseek", "model_id": "deepseek-v4.1"}

    def test_a_judge_proxying_the_producer_model_through_a_host_is_refused(self):
        judge = self.ProxyJudge("ollama", "deepseek-v4.1")
        with tempfile.TemporaryDirectory() as run_dir:
            with self.assertRaises(panel.ProducerIndependenceError) as caught:
                panel.run_panel([judge], run_dir, support.ctx(producer=dict(self.PRODUCER)))
        self.assertIn("deepseek", str(caught.exception).lower(), str(caught.exception))
        self.assertEqual(judge.calls, 0, "an independence violation is a refusal before any call")

    def test_a_host_serving_a_different_family_is_not_refused_for_independence(self):
        judge = self.ProxyJudge("ollama", "llama3.1-70b")
        with tempfile.TemporaryDirectory() as run_dir:
            try:
                panel.run_panel([judge], run_dir, support.ctx(producer=dict(self.PRODUCER)))
            except panel.ProducerIndependenceError as exc:
                self.fail("a genuinely different family was refused as the producer: %s" % exc)
            except Exception:
                pass    # other gates may refuse for unrelated reasons; not this test's subject
