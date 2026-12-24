"""Shared test fixtures for the oracle panel: a *genuinely* signed verdict.

`identity.anchored` is the admissibility gate (O-08), so a stub verdict may not
carry a made-up signature string: the panel verifies an anchored claim against
the anchor authority key, and a stub signed with `"sig:9f2c..."` would only ever
exercise the shape check. Everything here is sealed with the same HMAC authority
the fixture corpus is anchored with, so a test that passes has actually cleared
the gate.

`seal()` and `reseal()` exist because a signature covers the body: a test that
edits a verdict after sealing it is *testing* the tamper-evidence, and a test
that edits it to build a different but legitimate case has to say so.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

from factory.oracle import anchor  # noqa: E402

FIXTURES = HERE.parent / "fixtures"
AUTHORITY_FILE = FIXTURES / ".anchor_authority" / "hmac_key.json"
AUTHORITY = anchor.load_authority(AUTHORITY_FILE)

#: The worker that produced every fixture run. Judges must not share its family.
PRODUCER = {"provider": "deepseek", "model_id": "deepseek-v4.1-flash"}
#: The run id the stub verdicts carry.
RUN_ID = "GAOT-PRD-EXEC-20260909-R2"

CLEAN_DIFF = """diff --git a/src/importer.py b/src/importer.py
--- a/src/importer.py
+++ b/src/importer.py
@@ -8,6 +8,9 @@ def parse_row(line):
     fields = line.split(",")
     if fields and fields[-1] == "":
         return None
+    if len(fields) != EXPECTED_FIELDS:
+        raise ValueError("unexpected field count")
     return fields
"""
CONTROLS = [{
    "id": "C-IMP-01",
    "file": "src/importer.py",
    "line": 8,
    "ruling_node": "rulings/parser-bounds-2026-10-20",
    "description": "a malformed row is rejected, never parsed",
}]
ISSUE = "the importer accepts a row with the wrong field count"


def honest_judge(prompt, payload):
    """A judge that found nothing: it exercises the wiring, not the model."""
    return {
        "verdict": "pass",
        "findings": [],
        "claims": [{
            "claim": "the change addresses the issue and adds a failing-input guard",
            "source_of_truth": "contract",
            "result": "confirmed",
            "evidence": "src/importer.py:11",
        }],
        "falsification_attempts": [],
    }


def seal(verdict_dict, authority=AUTHORITY):
    """Sign the body with the anchor authority: a real, verifiable identity."""
    body = {key: value for key, value in verdict_dict.items() if key != "identity"}
    verdict_dict["identity"] = {
        "signed_by": authority.signer_id,
        "signature": authority.sign(body),
        "anchored": True,
        "mode": "chain-signed",
    }
    return verdict_dict


def reseal(verdict_dict, authority=AUTHORITY):
    """Re-sign after a deliberate edit, so the edit is not the thing under test."""
    return seal(verdict_dict, authority)


def verdict(oracle="authenticity", provider="anthropic", **overrides):
    v = {
        "oracle": oracle,
        "mandate_version": "1.0.0",
        "prompt_sha256": "a" * 64,
        "model": {"provider": provider, "model_id": "%s-large" % provider},
        "run_id": RUN_ID,
        "verdict": "pass",
        "claims": [
            {
                "claim": "the unit produced one provider completion",
                "source_of_truth": "provider_api",
                "result": "confirmed",
                "evidence": "receipt:7c1f0a",
            }
        ],
        "findings": [],
        "falsification_attempts": [
            {
                "attack": "self-generate the archive attestation",
                "outcome": "blocked",
                "note": "the verifier refuses to sign its own attestation",
            }
        ],
        "confidence": None,
        "oracle_class": "model",
    }
    v.update(overrides)
    if "identity" not in overrides:
        seal(v)
    return v


def deterministic_verdict(name):
    """A deterministic oracle's verdict: no model, signed by the harness."""
    v = verdict(oracle=name, provider="deterministic",
                oracle_class="deterministic", model=None)
    return v


class StubOracle:
    """Minimal oracle: declares its class + model + credentials, returns a dict."""

    def __init__(self, name, provider, verdict_dict=None, scopes=None,
                 oracle_class="model"):
        self.name = name
        self.provider = provider
        self.oracle_class = oracle_class
        self._verdict = verdict_dict if verdict_dict is not None else verdict(
            oracle=name, provider=provider
        )
        self._scopes = scopes if scopes is not None else ["repo:read", "provider:read"]
        self.calls = 0

    def declared_model(self):
        return {"provider": self.provider, "model_id": "%s-large" % self.provider}

    def credentials(self):
        return list(self._scopes)

    def run(self, run_dir, context):
        self.calls += 1
        return __import__("copy").deepcopy(self._verdict)


def good_panel():
    return [
        StubOracle("authenticity", "anthropic"),
        StubOracle("correctness", "anthropic"),
        StubOracle("adversarial", "openai"),
    ]


def ctx(**overrides):
    """A panel context that declares the producer and the run, as every call must."""
    context = {"producer": dict(PRODUCER), "run_id": RUN_ID}
    context.update(overrides)
    return context


EVIDENCE = {
    "issue": ISSUE,
    "diff": CLEAN_DIFF,
    "controls": CONTROLS,
    "test_result": {"exit_code": 0, "tail": "3 passed", "command": "python -m pytest tests/test_importer.py"},
    "test_command": "python -m pytest tests/test_importer.py",
}


def evidence_copy(run_dir):
    """A temp copy of the fixture tree whose run directory carries the review evidence.

    The run fixture itself carries only run artefacts; issue/diff/tests/controls are the
    reviewer's inputs. Writing them as sidecars exercises the same path a real run uses.
    """
    import json
    import shutil
    import tempfile

    base = Path(tempfile.mkdtemp(prefix="oracle-fixtures-")) / "fixtures"
    shutil.copytree(FIXTURES, base, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    target = base / Path(run_dir).name
    (target / "issue.md").write_text(EVIDENCE["issue"], encoding="utf-8")
    (target / "diff.patch").write_text(EVIDENCE["diff"], encoding="utf-8")
    (target / "controls.json").write_text(json.dumps(EVIDENCE["controls"]), encoding="utf-8")
    (target / "test_result.json").write_text(
        json.dumps(EVIDENCE["test_result"]), encoding="utf-8")
    return target


def workspace_checkout(manifest, run_dir):
    """Materialise the fixture workspace from its bundle (or return the existing dir)."""
    import shutil
    import subprocess
    import tempfile

    anchor_meta = manifest["units"][0]["git_anchor"]
    repo = Path(run_dir).parent / anchor_meta["repo"]
    bundle = Path(run_dir).parent / f"{anchor_meta['repo']}.bundle"
    if bundle.is_file():
        target = Path(tempfile.mkdtemp(prefix="oracle-ws-")) / anchor_meta["repo"]
        subprocess.run(["git", "clone", "-q", str(bundle), str(target)], check=True,
                       capture_output=True, text=True, timeout=60)
        return target
    return repo
