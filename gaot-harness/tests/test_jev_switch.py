"""The JEV switch: off by default, explicit when on, and an enabled run the contract accepts.

This file exists because the switch shipped once with only its OFF path exercised. Enabling it
produced runs that a 1.1.2 verifier rejected with ``ledger_kind_unknown``, and the obvious
mistyping ``{"jev": "true"}`` raised *after* ``run/start`` was durable - a torn run with a
chain-valid ledger and no ``run/end``. A switch tested only in the off position is not a switch,
it is a guess.

Four things are asserted:

1. every documented way of asking for JEV on works, and every way of asking for off is honoured,
   including "the manifest wins over the environment";
2. a non-boolean value is REFUSED as a decision but never raises, because this runs after the
   run has begun and an exception would corrupt the run rather than protect it;
3. a real dry run with JEV enabled writes ``unit/classified`` and the independent verifier does
   not reject the kind;
4. the kind vocabulary the verifier applies is the contract's, driven through the verifier rather
   than read back off the JSON: an undeclared kind is rejected, a required kind removed from the
   contract makes a sound run fail, and the new kind is not free - a ``unit/classified`` entry in
   a run that never enabled classification is refused (A2c).

Run:  cd gaot-harness && python -m unittest tests.test_jev_switch -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import tempfile
import unittest
from typing import Any

HERE = pathlib.Path(__file__).resolve()
REPO = HERE.parents[2]
KERNEL_PATH = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"
CONTRACT_PATH = REPO / "gaot-harness" / "contract" / "run_contract.json"
VERIFIER_PATH = REPO / "gaot-harness" / "contract" / "verify_run_v2.py"

# "the caller said nothing about jev_enabled", as opposed to "the caller said false".
_UNSET = object()

# The four kinds 1.2.0 still requires, on top of the optional unit/classified.
REQUIRED_KINDS = ("run/start", "unit/start", "unit/outcome", "run/end")


def load_kernel():
    spec = importlib.util.spec_from_file_location("gaot1_kernel_jev_switch", KERNEL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_verifier():
    """Import the verifier in-process, so the tests drive its own functions, not its JSON."""
    spec = importlib.util.spec_from_file_location("verify_run_v2_jev_switch", VERIFIER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


K = load_kernel()


class TheSwitchIsExplicit(unittest.TestCase):
    """Off unless asked for, and every documented spelling understood."""

    def decide(self, manifest, env=None):
        """Call the kernel's own resolver with GAOT_JEV set exactly as the case needs."""
        previous = os.environ.get("GAOT_JEV")
        try:
            if env is None:
                os.environ.pop("GAOT_JEV", None)
            else:
                os.environ["GAOT_JEV"] = env
            return K.jev_enabled(manifest)
        finally:
            os.environ.pop("GAOT_JEV", None)
            if previous is not None:
                os.environ["GAOT_JEV"] = previous

    def test_off_by_default(self):
        self.assertFalse(self.decide({"units": []}))

    def test_nested_true(self):
        self.assertTrue(self.decide({"jev": {"enabled": True}}))

    def test_nested_false_beats_a_truthy_environment(self):
        """The manifest states an opinion, so it wins - including when it says no."""
        self.assertFalse(self.decide({"jev": {"enabled": False}}, env="1"))

    def test_manifest_true_beats_a_falsy_environment(self):
        self.assertTrue(self.decide({"jev": {"enabled": True}}, env="0"))

    def test_shorthand_boolean(self):
        self.assertTrue(self.decide({"jev": True}))
        self.assertFalse(self.decide({"jev": False}, env="1"))

    def test_string_forms_are_understood(self):
        for truthy in ("true", "TRUE", "1", "yes", "on"):
            self.assertTrue(self.decide({"jev": {"enabled": truthy}}), truthy)
        for falsy in ("false", "FALSE", "0", "no", "off"):
            self.assertFalse(self.decide({"jev": {"enabled": falsy}}), falsy)

    def test_environment_used_only_when_the_manifest_is_silent(self):
        self.assertTrue(self.decide({}, env="1"))
        self.assertFalse(self.decide({}, env="0"))
        self.assertFalse(self.decide({"jev": None}, env=None))

    def test_an_empty_object_is_silent_but_a_mis_spelling_is_a_statement(self):
        """Two spellings of 'nothing stated' used to behave oppositely, and neither was tested."""
        self.assertTrue(self.decide({"jev": {}}, env="1"),
                        "an empty object states nothing, so the environment decides")
        self.assertFalse(self.decide({"jev": {"Enabled": True}}, env="1"),
                         "a non-empty object naming no `enabled` key is unreadable, not silent")

    def test_a_non_boolean_is_off_and_never_raises(self):
        """This runs after run/start is durable: raising here would tear the run in half."""
        for malformed in ({"jev": {"enabled": [1]}}, {"jev": ["a"]}, {"jev": 3},
                          {"jev": "maybe"}, {"jev": {"enabled": {"deep": True}}},
                          {"jev": {"enabled": 1}}, {"jev": {"enabled": 0}}):
            self.assertFalse(self.decide(malformed), malformed)
            # An unreadable statement must not be rescued into "on" by the environment. This was a
            # real defect: a manifest saying off as `0` turned classification ON whenever
            # GAOT_JEV=1 was set, and the matrix could not see it because it cleared the variable.
            self.assertFalse(self.decide(malformed, env="1"), f"{malformed} with GAOT_JEV=1")

    def test_a_malformed_manifest_is_reported_not_silent(self):
        lines: list[str] = []
        K.jev_enabled({"jev": "maybe"}, lines.append)
        self.assertTrue(any("not a boolean" in line for line in lines), lines)


# --------------------------------------------------------------------------- synthetic runs


def canonical(obj) -> str:
    """Byte-identical to the kernel's durability.canonical_json."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def chained_ledger(entries: list[tuple[str, dict]]) -> str:
    """One hash-chained line per (kind, payload), exactly as the kernel writes them."""
    prev = "0" * 64
    lines: list[str] = []
    for seq, (kind, payload) in enumerate(entries, start=1):
        ts = f"2026-10-27T00:00:{seq:02d}+00:00"
        body = canonical({"seq": seq, "ts_utc": ts, "kind": kind, "payload": payload})
        digest = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        lines.append(json.dumps({"seq": seq, "ts_utc": ts, "kind": kind, "payload": payload,
                                 "prev_hash": prev, "entry_hash": digest}, sort_keys=True))
        prev = digest
    return "\n".join(lines) + "\n"


class SyntheticRunCase(unittest.TestCase):
    """A throwaway run directory holding the only two artefacts A2 reads.

    A2 declares no dependencies, so manifest.json plus ledger.jsonl is enough to reach a verdict
    on it; the other twelve artefacts fail here for their own reasons and are not the subject.
    Nothing is read from the production corpus and nothing is written to it.
    """

    unit_id = "WU-JEV-01"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="jev-kind-")
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()
        self.verifier = load_verifier()

    # -- building -------------------------------------------------------------
    def build_run(self, *, jev_enabled: Any = _UNSET, classified: dict | None = None,
                  extra_kinds: tuple[tuple[str, dict], ...] = ()) -> pathlib.Path:
        run_dir = self.root / "run"
        run_dir.mkdir(parents=True, exist_ok=True)
        manifest = {
            "run_id": "JEV-KIND-20261027",
            "dry_run": True,
            "started": "2026-10-27T00:00:00+00:00",
            "finished": "2026-10-27T00:01:00+00:00",
            "units": [{"work_unit": self.unit_id, "role": "security_auditor",
                       "outcome": "dry_run_wiring"}],
        }
        if jev_enabled is not _UNSET:
            manifest["jev_enabled"] = jev_enabled
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        entries: list[tuple[str, dict]] = [
            ("run/start", {"started_at": "2026-10-27T00:00:00+00:00"}),
            ("unit/start", {"unit_id": self.unit_id}),
        ]
        if classified is not None:
            entries.append(("unit/classified", classified))
        entries.extend(extra_kinds)
        entries.append(("unit/outcome", {"unit_id": self.unit_id, "outcome": "dry_run_wiring"}))
        entries.append(("run/end", {"finished_at": "2026-10-27T00:01:00+00:00"}))
        (run_dir / "ledger.jsonl").write_text(chained_ledger(entries), encoding="utf-8")
        return run_dir

    def well_formed(self, **overrides) -> dict:
        payload = {"unit_id": self.unit_id, "decision_point": "pre_dispatch",
                   "recommended": "security_auditor", "confidence": 0.91,
                   "confidence_kind": "measured", "refused": False}
        payload.update(overrides)
        return payload

    # -- the contract, edited -------------------------------------------------
    def contract_copy(self, *, drop_kind: str | None = None) -> pathlib.Path:
        data = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        if drop_kind is not None:
            data["ledger_kinds"] = [k for k in data["ledger_kinds"] if k != drop_kind]
        path = self.root / "contract.json"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return path

    # -- driving --------------------------------------------------------------
    def verify(self, run_dir: pathlib.Path, contract_path: pathlib.Path | None = None) -> dict:
        return self.verifier.verify(run_dir, contract_path or CONTRACT_PATH, inbox=self.inbox)

    @staticmethod
    def a2(report: dict) -> dict:
        return next(item for item in report["artefacts"] if item["id"] == "A2")


class TheKindVocabularyIsAppliedNotListed(SyntheticRunCase):
    """The verifier's own kind check decides, and the contract is what it reads.

    These replace two assertions that could not fail for the right reason: "unit/classified is in
    ledger_kinds" (a list edited in the same commit as the test) and "the four kinds are still
    present" (membership, which proves nothing about what the verifier does with them). A kind is
    admitted because `ledger_kind_allowed` admits it, so that is what is exercised.
    """

    def test_the_verifiers_kind_check_accepts_what_the_contract_declares(self):
        module = self.verifier
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        for kind in REQUIRED_KINDS + ("unit/classified",):
            self.assertTrue(module.ledger_kind_allowed(kind, contract), kind)
        for undeclared in ("unit/forged", "run/abandoned", "", None, 7):
            self.assertFalse(module.ledger_kind_allowed(undeclared, contract), undeclared)
        # A contract that declares no usable vocabulary admits nothing: closed, not open.
        self.assertFalse(module.ledger_kind_allowed("run/end", {}))
        self.assertFalse(module.ledger_kind_allowed("run/end", {"ledger_kinds": "run/end"}))

    def test_an_undeclared_kind_is_rejected_by_the_verifier(self):
        run_dir = self.build_run(extra_kinds=(("unit/forged", {"unit_id": self.unit_id}),))
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("ledger_kind_unknown", entry["codes"], entry)

    def test_a_contract_that_drops_a_required_kind_makes_a_sound_run_fail(self):
        """Membership in a list is not requirement. Removing each of the four must bite."""
        run_dir = self.build_run()
        self.assertEqual(self.a2(self.verify(run_dir))["status"], "PASS",
                         "the fixture must be sound before a kind is removed")
        for kind in REQUIRED_KINDS:
            with self.subTest(kind=kind):
                entry = self.a2(self.verify(run_dir, self.contract_copy(drop_kind=kind)))
                self.assertEqual(entry["status"], "FAIL",
                                 f"a contract without {kind} still passed A2: {entry}")
                self.assertIn("ledger_kind_unknown", entry["codes"], entry)

    def test_a2_prose_lists_the_same_vocabulary_the_contract_declares(self):
        """The document and the machine must agree, or re-deriving A2 recreates the 1.2.0 bug."""
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        prose = contract["artefacts"][1]["byte_check"]
        start = prose.index("{", prose.index("kinds drawn from"))
        spelled = [part.strip() for part in prose[start + 1:prose.index("}", start)].split(",")]
        self.assertEqual(spelled, contract["ledger_kinds"],
                         "A2's prose vocabulary and ledger_kinds disagree")
        # ...and the mandatory four are described as mandatory, not as one option among five.
        tail = prose[prose.index("}", start):][:160]
        self.assertIn("mandatory", tail, tail)

    def test_the_declaring_contract_version_is_supported_by_the_verifier(self):
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        self.assertIn(contract["version"], self.verifier.SUPPORTED_CONTRACT_VERSIONS)


class AClassificationEntryMustBeBacked(SyntheticRunCase):
    """A2c: the kind is not free once it is declared.

    The review's construction: ``{"garbage": true, "recommended": "totally_bogus_role"}`` in a run
    whose manifest has no ``jev_enabled`` key passed A2 with zero codes.
    """

    def test_a_forged_entry_in_a_run_that_never_enabled_classification_fails(self):
        run_dir = self.build_run(classified={"garbage": True,
                                             "recommended": "totally_bogus_role"})
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", "a forged classification passed A2")
        self.assertIn("classified_without_jev", entry["codes"], entry)
        # It also names no unit and no decision point, which is its own finding.
        self.assertIn("classified_payload_invalid", entry["codes"], entry)

    def test_jev_enabled_false_is_not_enablement(self):
        run_dir = self.build_run(jev_enabled=False, classified=self.well_formed())
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("classified_without_jev", entry["codes"], entry)
        self.assertNotIn("classified_payload_invalid", entry["codes"], entry)

    def test_an_entry_without_a_decision_point_fails_even_in_an_enabled_run(self):
        payload = self.well_formed()
        payload.pop("decision_point")
        run_dir = self.build_run(jev_enabled=True, classified=payload)
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("classified_payload_invalid", entry["codes"], entry)
        self.assertNotIn("classified_without_jev", entry["codes"], entry)

    def test_a_blank_unit_id_is_not_an_identifier(self):
        run_dir = self.build_run(jev_enabled=True, classified=self.well_formed(unit_id="   "))
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("classified_payload_invalid", entry["codes"], entry)

    def test_an_entry_for_an_undeclared_unit_fails(self):
        """A2c used to launder fabricated records for units that never existed."""
        run_dir = self.build_run(jev_enabled=True,
                                 classified=self.well_formed(unit_id="WU-GHOST-99"))
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("classified_unknown_unit", entry["codes"], entry)

    def test_two_entries_for_the_same_decision_fail(self):
        """The contract says one entry per (unit, decision point); two means neither is trustworthy."""
        run_dir = self.build_run(jev_enabled=True, classified=self.well_formed(),
                                 extra_kinds=(("unit/classified", self.well_formed()),))
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "FAIL", entry)
        self.assertIn("classified_duplicate", entry["codes"], entry)

    def test_two_decision_points_for_one_unit_are_allowed(self):
        """Uniqueness is per decision point, not per unit: a unit legitimately decides twice."""
        run_dir = self.build_run(jev_enabled=True, classified=self.well_formed(),
                                 extra_kinds=(("unit/classified",
                                               self.well_formed(decision_point="role.select")),))
        entry = self.a2(self.verify(run_dir))
        self.assertNotIn("classified_duplicate", entry["codes"], entry)
        self.assertNotIn("classified_unknown_unit", entry["codes"], entry)

    def test_a_well_formed_entry_in_an_enabled_run_passes_a2(self):
        run_dir = self.build_run(jev_enabled=True, classified=self.well_formed())
        entry = self.a2(self.verify(run_dir))
        self.assertEqual(entry["status"], "PASS", entry)
        self.assertEqual(entry["codes"], [], entry)

    def test_the_check_is_documented_in_the_contract_it_enforces(self):
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        a2 = contract["artefacts"][1]
        sub_checks = a2.get("sub_checks") or []
        self.assertIn("A2c", [sub["id"] for sub in sub_checks],
                      "a code with no contract sub-check is invisible to a reader")
        codes = set(a2["codes"])
        self.assertIn("classified_without_jev", codes)
        self.assertIn("classified_payload_invalid", codes)
        a2c = next(sub for sub in sub_checks if sub["id"] == "A2c")
        self.assertEqual(a2c["severity"], "blocking")


class AnEnabledRunVerifies(unittest.TestCase):
    """End to end: the enabled path produces the kind and the verifier does not reject it."""

    def test_jev_on_dry_run_records_the_kind_and_passes_the_kind_check(self):
        from fastapi.testclient import TestClient

        from service.app import create_app
        from service.tests.support import idempotent_headers, make_settings, write_manifest

        tmp = pathlib.Path(tempfile.mkdtemp(prefix="jev-switch-"))
        try:
            manifest = write_manifest(tmp, jev={"enabled": True})
            settings = make_settings(tmp)
            client = TestClient(create_app(settings))
            headers = {**idempotent_headers(), "Authorization": f"Bearer {settings.token}"}
            response = client.post("/v1/runs", headers=headers,
                                   json={"manifest": str(manifest), "dryRun": True})
            self.assertEqual(response.status_code, 200, response.text)
            run_dir = settings.runs_dir / response.json()["runId"]

            ledger = run_dir / "ledger.jsonl"
            for _ in range(120):
                if ledger.is_file() and "run/end" in ledger.read_text(encoding="utf-8"):
                    break
                import time
                time.sleep(0.5)
            kinds = [json.loads(line)["kind"]
                     for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertIn("unit/classified", kinds, kinds)
            self.assertEqual(kinds[0], "run/start")
            self.assertEqual(kinds[-1], "run/end")

            data = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(data["jev_enabled"], "the durable manifest must record the switch")

            module = load_verifier()
            report = module.verify(run_dir, CONTRACT_PATH, inbox=tmp / "inbox")
            codes = json.dumps(report)
            self.assertNotIn("ledger_kind_unknown", codes,
                             "an enabled run must not be rejected for the kind it declares")
            a2 = next(item for item in report["artefacts"] if item["id"] == "A2")
            self.assertEqual(a2["status"], "PASS", a2)
            self.assertNotIn("classified_without_jev", a2["codes"], a2)
            self.assertNotIn("classified_payload_invalid", a2["codes"], a2)
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
