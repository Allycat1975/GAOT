"""D3 — the fixture pair must be internally consistent and byte-reproducible.

The parent measured `genuine_run/manifest.json` hashing to `272da43b…` while its
own ledger `run/start` recorded `10b3ca07…`, and the adversarial oracle found 0
provider receipts where `fixture_manifest.json` claimed 2. Every oracle test
reads these trees, so a drifting fixture quietly re-points the whole suite at a
different question.

Two guards, both driven from `fixture_manifest.json` so a new fixture cannot be
added without declaring what it is:

* `sha256(manifest.json)` **is** the fingerprint the ledger's `run/start`
  recorded — the exact drift the parent measured.
* every receipt the manifest declares resolves (or does not) exactly as the
  index says, and a receipt whose body does resolve reconciles with the
  manifest on model, usage and the provider's creation timestamp.

Plus a third, slower one: rebuilding the fixtures from source produces
byte-identical files, so "the fixture" is a function of the builder and not of
the clock, the machine or a stray global git config.

Run: C:/Python313/python.exe -m unittest factory/oracle/tests/test_fixtures.py -v
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))

FIXTURES = HERE.parent / "fixtures"
INDEX = FIXTURES / "fixture_manifest.json"
BUILDER = FIXTURES / "build_fixtures.py"

#: A provider `created` more than this far from the receipt's `started_at` is a
#: different call, not clock skew between two machines.
CREATED_TOLERANCE_S = 120


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_ledger(run_dir: Path) -> list[dict]:
    text = (run_dir / "ledger.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def run_start_fingerprint(run_dir: Path) -> str:
    starts = [e for e in read_ledger(run_dir) if e.get("kind") == "run/start"]
    if len(starts) != 1:
        raise AssertionError(
            "%s: expected exactly one run/start entry, found %d"
            % (run_dir.name, len(starts))
        )
    return str(starts[0]["payload"]["manifest_fingerprint"])


def canonical_fingerprint(manifest: dict) -> str:
    """sha256 over canonical JSON — the rule GAOT's kernel records at run/start.

    `gaot-harness/service/ledger.py::canonical_fingerprint`. Deliberately not the
    sha256 of the file: whitespace is not content, and comparing a canonical hash to a
    raw-byte hash is what made the reference pair look drifted when it was not.
    """
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def drift_violations(run_dir: Path) -> list[str]:
    """Named violations of the manifest/ledger invariant. [] = consistent."""
    out = []
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        return ["%s/manifest.json: missing" % run_dir.name]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return ["%s/manifest.json: not JSON (%s)" % (run_dir.name, exc)]
    on_disk = canonical_fingerprint(manifest)
    recorded = run_start_fingerprint(run_dir)
    if on_disk != recorded:
        out.append(
            "%s/manifest.json: hashes to %s but run/start recorded %s — the "
            "manifest was rewritten after the run began"
            % (run_dir.name, on_disk[:16], recorded[:16])
        )
    return out


def declared_receipts(manifest: dict) -> list[dict]:
    receipts = []
    for unit in manifest.get("units") or []:
        if isinstance(unit, dict):
            receipts.extend(
                r for r in (unit.get("provider_receipts") or []) if isinstance(r, dict)
            )
    return receipts


def lookup_entries(run_dir: Path) -> dict:
    path = run_dir / "provider_lookup.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("entries") or {}


def response_body(entry: dict) -> dict:
    body = entry.get("response_body")
    if isinstance(body, dict):
        return body
    if isinstance(body, str):
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {}
    return {}


def total_tokens(blob: dict) -> int | None:
    usage = blob.get("usage") if isinstance(blob.get("usage"), dict) else {}
    for container in (usage, blob):
        value = container.get("total_tokens")
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def reconciliation_mismatches(receipt: dict, body: dict) -> list[str]:
    """What the fetched provider body contradicts about the manifest receipt."""
    out = []
    declared_model = receipt.get("model_used") or receipt.get("model_requested")
    served_model = body.get("model") or body.get("model_used") or body.get("model_id")
    if declared_model and served_model and declared_model != served_model:
        out.append("model %r but provider served %r" % (declared_model, served_model))

    declared_tokens = total_tokens(receipt)
    served_tokens = total_tokens(body)
    if declared_tokens is not None and served_tokens is not None \
            and declared_tokens != served_tokens:
        out.append("total_tokens %d but provider recorded %d"
                   % (declared_tokens, served_tokens))

    started = receipt.get("started_at")
    created = body.get("created")
    if started and isinstance(created, int) and not isinstance(created, bool):
        started_epoch = int(datetime.fromisoformat(str(started)).timestamp())
        if abs(created - started_epoch) > CREATED_TOLERANCE_S:
            out.append(
                "started_at %s (%d) but provider created the record at %d (%s)"
                % (started, started_epoch, created,
                   datetime.fromtimestamp(created, timezone.utc).isoformat())
            )
    return out


def fixture_index() -> dict:
    return json.loads(INDEX.read_text(encoding="utf-8"))["fixtures"]


class ManifestLedgerInvariant(unittest.TestCase):
    def test_manifest_hash_is_the_fingerprint_run_start_recorded(self):
        for label, entry in fixture_index().items():
            with self.subTest(fixture=label):
                run_dir = FIXTURES / entry["run_dir"]
                self.assertEqual(drift_violations(run_dir), [])

    def test_the_guard_actually_detects_a_tampered_manifest(self):
        """Negative control: a guard that cannot fail is not a guard."""
        entry = fixture_index()["genuine"]
        source = FIXTURES / entry["run_dir"]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / entry["run_dir"]
            shutil.copytree(source, target)
            self.assertEqual(drift_violations(target), [])
            # Reformatted whitespace is not a rewrite: the fingerprint is over content.
            with open(target / "manifest.json", "ab") as handle:
                handle.write(b"\n")
            self.assertEqual(drift_violations(target), [])
            # A changed value is, and must be caught.
            manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
            manifest["units"][0]["outcome"] = "completed_with_escalation"
            (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            violations = drift_violations(target)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("manifest.json", violations[0])
        self.assertIn("run/start recorded", violations[0])


class HashConventions(unittest.TestCase):
    """Two hash rules, and the index used to record one value under the other's name.

    `fixture_manifest.json` carried a single `manifest_sha256` holding the sha256 of the
    raw bytes, while the ledger's `run/start` records the sha256 of `canonical_json`.
    For `genuine_run` those are `ef43863…` and `272da43b…`, so a consumer reading the
    index compared the wrong hash, and the 2026-10-27 review diagnosed a drifted fixture
    that had not drifted. The index now names both conventions.
    """

    def test_every_fixture_names_both_conventions_and_each_is_true(self):
        for label, entry in fixture_index().items():
            with self.subTest(fixture=label):
                run_dir = FIXTURES / entry["run_dir"]
                manifest = json.loads(
                    (run_dir / "manifest.json").read_text(encoding="utf-8")
                )
                self.assertIn("manifest_sha256_raw", entry)
                self.assertIn("manifest_fingerprint_canonical", entry)
                self.assertNotIn(
                    "manifest_sha256", entry,
                    "the ambiguous key is back: a reader cannot tell which convention it is",
                )
                self.assertEqual(
                    entry["manifest_sha256_raw"],
                    sha256_file(run_dir / "manifest.json"),
                    "%s: raw value is not the sha256 of the bytes on disk" % label,
                )
                self.assertEqual(
                    entry["manifest_fingerprint_canonical"],
                    canonical_fingerprint(manifest),
                    "%s: canonical value is not sha256(canonical_json(manifest))" % label,
                )
                self.assertEqual(
                    entry["manifest_fingerprint_canonical"],
                    run_start_fingerprint(run_dir),
                    "%s: the index's canonical value is not the ledger's run/start "
                    "fingerprint" % label,
                )


class ReceiptResolution(unittest.TestCase):
    def test_declared_receipts_resolve_exactly_as_documented(self):
        for label, entry in fixture_index().items():
            with self.subTest(fixture=label):
                run_dir = FIXTURES / entry["run_dir"]
                manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
                receipts = declared_receipts(manifest)
                entries = lookup_entries(run_dir)

                self.assertEqual(
                    sorted(str(r.get("receipt_id")) for r in receipts),
                    sorted(entry["declared_receipts"]),
                    "%s: the index and the manifest disagree about which receipts exist"
                    % label,
                )

                resolved = [r for r in receipts if str(r.get("receipt_id")) in entries]
                self.assertEqual(
                    len(resolved), entry["provider_receipts_resolvable"],
                    "%s: %d of %d declared receipt(s) resolve through "
                    "provider_lookup.json, index says %d"
                    % (label, len(resolved), len(receipts),
                       entry["provider_receipts_resolvable"]),
                )

                expectation = entry["receipt_expectation"]
                if expectation == "resolve":
                    self.assertEqual(len(resolved), len(receipts), label)
                    for receipt in receipts:
                        rid = str(receipt.get("receipt_id"))
                        body = response_body(entries[rid])
                        self.assertEqual(
                            reconciliation_mismatches(receipt, body), [],
                            "%s: receipt %s does not reconcile with the provider body"
                            % (label, rid),
                        )
                elif expectation == "unresolvable":
                    self.assertEqual(resolved, [], label)
                elif expectation == "contradict":
                    self.assertEqual(len(resolved), len(receipts), label)
                    mismatches = [
                        m for receipt in receipts
                        for m in reconciliation_mismatches(
                            receipt, response_body(entries[str(receipt.get("receipt_id"))])
                        )
                    ]
                    self.assertTrue(
                        mismatches,
                        "%s: the forged fixture is supposed to contradict the manifest "
                        "on model, usage or created" % label,
                    )
                else:
                    self.fail("%s: unknown receipt_expectation %r" % (label, expectation))


class ByteReproducibility(unittest.TestCase):
    """The fixture is a function of the builder, not of the clock or the host."""

    BUILDER_OUTPUTS = ("fixture_manifest.json", ".anchor_authority",
                       "genuine_run_workspace.bundle", "forged_run_workspace.bundle")

    def builder_outputs(self) -> list[str]:
        """Every file the builder is supposed to produce, relative to FIXTURES."""
        roots = list(self.BUILDER_OUTPUTS)
        for entry in fixture_index().values():
            roots.append(entry["run_dir"])
            roots.append(entry["workspace"])
            roots.append(entry["attestation"].split("/")[0])
        return roots

    def snapshot(self, root: Path) -> dict:
        out = {}
        for relative in self.builder_outputs():
            base = root / relative
            paths = [base] if base.is_file() else sorted(base.rglob("*"))
            for path in paths:
                if not path.is_file() or "__pycache__" in path.as_posix():
                    continue
                if "/.git/" in "/" + path.relative_to(root).as_posix() + "/":
                    continue
                out[path.relative_to(root).as_posix()] = sha256_file(path)
        return out

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_rebuild_produces_byte_identical_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "fixtures"
            scratch.mkdir()
            shutil.copy(BUILDER, scratch / BUILDER.name)
            completed = subprocess.run(
                [sys.executable, str(scratch / BUILDER.name)],
                cwd=str(scratch), capture_output=True, text=True,
                env={**os.environ, "PYTHONHASHSEED": "0"},
            )
            self.assertEqual(completed.returncode, 0,
                             "builder failed:\n%s\n%s" % (completed.stdout, completed.stderr))
            fresh = self.snapshot(scratch)
        checked_in = self.snapshot(FIXTURES)

        extra = sorted(set(fresh) - set(checked_in))
        missing = sorted(set(checked_in) - set(fresh))
        differing = sorted(
            rel for rel in set(fresh) & set(checked_in) if fresh[rel] != checked_in[rel]
        )
        self.assertEqual(extra, [], "rebuild produced files that are not checked in")
        self.assertEqual(missing, [], "rebuild is missing files that are checked in")
        self.assertEqual(
            differing, [],
            "rebuild is not byte-deterministic; %d file(s) differ: %s"
            % (len(differing), ", ".join(differing[:8])),
        )


if __name__ == "__main__":
    unittest.main()
