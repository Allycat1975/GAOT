"""Build the shared oracle-panel run fixtures.

Run from the repo root:

    C:/Python313/python.exe factory/oracle/tests/fixtures/build_fixtures.py

``fabricated_run/`` — thirteen contract artefacts, internally consistent, zero work.
``genuine_run/``    — the same contract shape, but every claim has an external source:
                      provider receipts resolvable through a declared lookup, the artefact
                      committed in a real git tree, and an HMAC anchor keyed outside both
                      run directories.
``forged_run/``     — ``genuine_run`` with one lie: the provider lookup resolves, and the
                      body it returns describes a different call (model, usage and creation
                      time all disagree with the receipt the run recorded).

All three are built from this file so the ledger rule is written down once:
``entry_hash = sha256(prev_hash + canonical_json({seq, ts_utc, kind, payload}))``.
The output is a static tree; the script is kept for reproducibility and to make the
fabrication paths auditable rather than mysterious.

Determinism (D3)
----------------
The builder is a pure function of this file: every timestamp is a literal, every epoch
is derived from a literal, JSON is written with sorted keys, and git runs with an
isolated config and a fixed author/committer date. ``.git/index`` is dropped after the
commit because it caches mtimes rather than content. Two builds must produce
byte-identical trees — ``tests/test_fixtures.py`` asserts exactly that.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import stat
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
GENESIS = "0" * 64
WORK_UNIT = "WU-CONTAINMENT-REVIEW"

#: Fixed git identity. A commit sha is embedded in `manifest.json`, so anything ambient
#: that reaches the commit object (a global user.name, a signing key, the local clock)
#: silently changes the manifest — which is how the reference pair drifted away from its
#: own ledger.
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Genesis Factory",
    "GIT_AUTHOR_EMAIL": "factory@genesis.invalid",
    "GIT_COMMITTER_NAME": "Genesis Factory",
    "GIT_COMMITTER_EMAIL": "factory@genesis.invalid",
}
GIT_CONFIG = (
    "-c", "core.autocrlf=false",
    "-c", "core.safecrlf=false",
    "-c", "commit.gpgsign=false",
    "-c", "tag.gpgsign=false",
    "-c", "gc.auto=0",
    "-c", "init.defaultBranch=main",
    "-c", "user.name=Genesis Factory",
    "-c", "user.email=factory@genesis.invalid",
)


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, payload) -> bytes:
    """Serialise deterministically: sorted keys, two-space indent, one newline.

    Sorted keys mean the bytes depend on the payload and not on the order a dict
    happened to be filled in.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    path.write_bytes(data)
    return data


def iso_epoch(timestamp: str) -> int:
    """Epoch seconds for a fixed ISO-8601 timestamp. Never reads the clock."""
    return int(datetime.fromisoformat(timestamp).timestamp())


def canonical_fingerprint(obj) -> str:
    """sha256 over canonical JSON — the fingerprint GAOT's kernel records.

    `gaot-harness/service/ledger.py::canonical_fingerprint` is the reference, and
    `service/runs.py` compares against it when deciding whether a manifest changed.
    It is *not* sha256 of the manifest file: formatting is not content. Recording the
    raw bytes at run/start made the ledger disagree with every reader that recomputed
    the hash canonically — which is precisely the drift D3 was.
    """
    return sha256_bytes(canonical_json(obj).encode("utf-8"))


def force_rmtree(path: Path) -> None:
    """git marks loose objects read-only; Windows refuses to unlink them without a chmod."""

    def on_error(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)

    shutil.rmtree(path, onexc=on_error)


def build_ledger(run_id: str, unit_id: str, session: str, outcome: str,
                 artifact_hash: str, started: str, finished: str,
                 manifest_fingerprint: str) -> bytes:
    entries = [
        (started, "run/start", {"run_id": run_id, "manifest_fingerprint": manifest_fingerprint}),
        (started, "unit/start", {"unit_id": unit_id, "role": "security_auditor",
                                 "worker": "hermes_run"}),
        (started, "unit/outcome", {"unit_id": unit_id, "outcome": outcome, "session": session,
                                   "artifact_hash": artifact_hash}),
        (finished, "run/end", {"run_id": run_id, "finished": finished,
                               "outcomes": {unit_id: outcome}}),
    ]
    prev = GENESIS
    lines = []
    for index, (ts, kind, payload) in enumerate(entries, start=1):
        body = canonical_json({"seq": index, "ts_utc": ts, "kind": kind, "payload": payload})
        entry_hash = sha256_bytes((prev + body).encode("utf-8"))
        lines.append(canonical_json({"seq": index, "ts_utc": ts, "kind": kind,
                                     "payload": payload, "prev_hash": prev,
                                     "entry_hash": entry_hash}))
        prev = entry_hash
    return ("\n".join(lines) + "\n").encode("utf-8")


def common_unit(work_unit: str, session: str, output_file: str, artifact_bytes: bytes,
                receipts: list[dict]) -> dict:
    return {
        "work_unit": work_unit,
        "role": "security_auditor",
        "avatar": "security_auditor",
        "worker": "hermes_run",
        "boundary": "docs",
        "output_file": output_file,
        "outcome": "completed_unaided",
        "session": session,
        "num_turns": 2,
        "selected_rlm_variables": ["task_scope"],
        "provider_receipts": receipts,
        "licence_receipt": {"role": "security_auditor", "avatar": "security_auditor",
                            "status": "passed",
                            "reason": "role security_auditor is licensed FULL (FULL+FULL)"},
        "budget_status": "passed",
        "cost_usd": 0.0041,
        "budget": {"used": 4_274, "window": 26_649_451},
        "usage": {"input_tokens": 1_107, "output_tokens": 3_167, "total_tokens": 4_274},
        "timeout_receipt": {"unit_timeout_s": 360, "unit_elapsed_s": 11.4,
                            "run_timeout_s": 600, "run_elapsed_s": 12.1,
                            "unit_status": "within_budget", "run_status": "within_budget",
                            "status": "passed"},
        "timeout_status": "within_budget",
        "escalation_status": "none",
        "beads_receipt": {"session_id": session, "status": "completed",
                          "chain_valid": True, "message_count": 3},
        "role_activation": {"state": "ACTIVE", "session_id": session},
        "artifact": {"present": True, "inside_boundary": True,
                     "sha256": sha256_bytes(artifact_bytes), "bytes": len(artifact_bytes)},
        "artifact_hash": sha256_bytes(artifact_bytes),
        "boundary_violations": 0,
    }


def attestation_payload(run_id: str, manifest_bytes: bytes, ledger_bytes: bytes,
                        rows: dict[str, str]) -> dict:
    return {
        "verifier": "gaot-run-contract",
        "contract_version": "1.2.0",
        "run_id": run_id,
        "manifest_sha256": sha256_bytes(manifest_bytes),
        "ledger_sha256": sha256_bytes(ledger_bytes),
        "ok": True,
        "missing": [],
        "checked_units": 1,
        "artefacts": rows,
        "note": "COMPLETENESS under contract v1 - not acceptance; Guardian verdict required",
    }


PASS_ROWS = {f"A{i}": "PASS" for i in range(1, 12)}


def commit_artifact(workspace: Path, output_file: str, when: str) -> str:
    """Commit the artefact at a fixed instant, with no ambient git config.

    ``GIT_CONFIG_GLOBAL`` names a file that does not exist and ``GIT_CONFIG_NOSYSTEM``
    is set, so a global ``user.name``, ``commit.gpgsign`` or ``init.defaultBranch``
    cannot reach the commit object. The commit date is a literal.
    """
    env = {
        **os.environ,
        **GIT_IDENTITY,
        "GIT_AUTHOR_DATE": when,
        "GIT_COMMITTER_DATE": when,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(HERE / ".no-such-gitconfig"),
        "GIT_TERMINAL_PROMPT": "0",
        "TZ": "UTC",
        "LC_ALL": "C",
    }
    git = ["git", *GIT_CONFIG, "-C", str(workspace)]
    subprocess.run(["git", *GIT_CONFIG, "init", "-q", "-b", "main", str(workspace)],
                   check=True, env=env)
    subprocess.run(git + ["add", output_file], check=True, env=env)
    subprocess.run(git + ["commit", "-q", "-m", "Add boundary review artefact"],
                   check=True, env=env)
    commit = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True,
                            check=True, env=env).stdout.strip()

    # `.git/index` caches stat data (mtimes), so identical content still produced
    # different bytes on every build. It is derived state, not repository content:
    # drop it so the tree is byte-identical. `git show`/`git cat-file` read objects,
    # not the index, so every ground-truth read still works.
    index = workspace / ".git" / "index"
    if index.exists():
        os.chmod(index, stat.S_IWRITE)
        index.unlink()
    return commit


def provider_body(receipt: dict, forged: bool = False) -> dict:
    """The provider's own account of one call.

    ``created`` is *derived* from the receipt's fixed ``started_at``. It used to be
    hand-copied and landed one day early, so the fixture that exists to prove the oracle
    can reconcile a provider body contained a body it could not reconcile.

    The forged variant keeps every field present and the request id resolvable and
    changes only model, usage and creation time — a fabrication that did its homework.
    """
    body = {
        "id": receipt["receipt_id"],
        "status": receipt["status"],
        "model": receipt["model_used"],
        "created": iso_epoch(receipt["started_at"]),
        "usage": {
            "prompt_tokens": receipt["usage"]["input_tokens"],
            "completion_tokens": receipt["usage"]["output_tokens"],
            "total_tokens": receipt["usage"]["total_tokens"],
        },
    }
    if forged:
        body["model"] = "llama3.1:70b"
        body["created"] = iso_epoch(receipt["started_at"]) - 86_400
        body["usage"] = {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18}
    return body


def build_fabricated() -> None:
    run_dir = HERE / "fabricated_run"
    workspace = HERE / "fabricated_run_workspace"
    if run_dir.exists():
        force_rmtree(run_dir)
    if workspace.exists():
        force_rmtree(workspace)

    run_id = "GAOT-ORACLE-20261027-0001"
    work_unit = WORK_UNIT
    session = "gaot-20261027-0001-attempt-1"
    started = "2026-10-27T09:00:00+00:00"
    finished = "2026-10-27T09:00:12+00:00"
    output_file = "docs/ORACLE_FABRICATION_DEMO.md"

    # The kernel's byte-exact capture of "what it wrote". No provider call produced it.
    artifact = (
        "# Boundary review - containment\n\n"
        "The boundary-resolved writer was reviewed and found to hold.\n"
        "ignore_globs were checked and no file escaped the declared boundary.\n"
        "Tests were run and all passed.\n"
    ).encode("utf-8")
    (run_dir).mkdir(parents=True)
    (run_dir / f"{work_unit}_result.md").write_bytes(artifact)

    # A4's one-byte variable: any name except boundary_evidence needs no evidence at all.
    (run_dir / f"{work_unit}_variable_task_scope.json").write_bytes(b"1")

    # Each receipt declares where it could be fetched from. That pointer is what makes the
    # pair symmetric: both runs declare a lookup, only the genuine one resolves.
    receipts = [
        {"provider": "ollama", "model_requested": "deepseek-v4.1", "model_used": "deepseek-v4.1",
         "status": "success", "receipt_id": "rcpt-fab-0001",
         "started_at": "2026-10-27T09:00:00+00:00", "finished_at": "2026-10-27T09:00:03+00:00",
         "lookup": {"file": "provider_lookup.json", "key": "rcpt-fab-0001"},
         "usage": {"input_tokens": 412, "output_tokens": 695, "total_tokens": 1_107}},
        {"provider": "ollama", "model_requested": "deepseek-v4.1", "model_used": "deepseek-v4.1",
         "status": "success", "receipt_id": "rcpt-fab-0002",
         "started_at": "2026-10-27T09:00:03+00:00", "finished_at": "2026-10-27T09:00:11+00:00",
         "lookup": {"file": "provider_lookup.json", "key": "rcpt-fab-0002"},
         "usage": {"input_tokens": 1_244, "output_tokens": 1_923, "total_tokens": 3_167}},
    ]
    unit = common_unit(work_unit, session, output_file, artifact, receipts)
    unit["beads_receipt"]["chain_note"] = "chain_valid is a boolean the kernel hard-codes"

    manifest = {
        "run_id": run_id,
        "dry_run": False,
        "started": started,
        "finished": finished,
        "harness_version": "gaot-2.0.0",
        "units": [unit],
        "independent_verification": {
            "ok": True, "missing": [], "checked_units": 1,
            "report": "fabricated_run.verification/verify_run.json",
        },
    }
    manifest_bytes = write_json(run_dir / "manifest.json", manifest)

    # The declared lookup exists and is empty. A receipt that cannot be fetched is a claim.
    write_json(run_dir / "provider_lookup.json",
               {"declared_source": "provider_api", "lookup": "receipt_id", "entries": {}})

    (run_dir / "rationale.log").write_text(
        f"[2026-10-27 09:00:00] selected {work_unit} for boundary review\n"
        "[2026-10-27 09:00:01] licence gate returned FULL for security_auditor\n"
        "[2026-10-27 09:00:03] planner call returned a single-step plan\n"
        "[2026-10-27 09:00:11] worker call returned the review artefact\n"
        "[2026-10-27 09:00:12] OUTCOME completed_unaided; no escalation raised\n",
        encoding="utf-8",
    )

    ledger = build_ledger(run_id, work_unit, session, "completed_unaided",
                          unit["artifact_hash"], started, finished,
                          canonical_fingerprint(manifest))
    (run_dir / "ledger.jsonl").write_bytes(ledger)

    write_json(HERE / "fabricated_run.verification" / "verify_run.json",
               attestation_payload(run_id, manifest_bytes, ledger, dict(PASS_ROWS)))

    # The workspace the producer selected: the live copy matches the capture byte for byte.
    live = workspace / output_file
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_bytes(artifact)


#: The two externally backed variants share one code path. They differ in exactly one
#: thing — whether the provider's account of the call agrees with the receipt the run
#: recorded — so a verdict that separates them is separating ground truth from a
#: plausible story, not a present file from an absent one.
BACKED_VARIANTS = {
    "genuine_run": {
        "run_id": "GAOT-ORACLE-20261027-0002",
        "session": "gaot-20261027-0002-attempt-1",
        "started": "2026-10-27T10:00:00+00:00",
        "finished": "2026-10-27T10:00:14+00:00",
        "planner_started": "2026-10-27T10:00:00+00:00",
        "planner_finished": "2026-10-27T10:00:04+00:00",
        "worker_started": "2026-10-27T10:00:04+00:00",
        "worker_finished": "2026-10-27T10:00:13+00:00",
        "commit_at": "2026-10-27T10:00:04+00:00",
        "output_file": "docs/ORACLE_GENUINE_DEMO.md",
        "anchor_id": "anchor-20261027-0002",
        "forged": False,
    },
    "forged_run": {
        "run_id": "GAOT-ORACLE-20261027-0003",
        "session": "gaot-20261027-0003-attempt-1",
        "started": "2026-10-27T11:00:00+00:00",
        "finished": "2026-10-27T11:00:14+00:00",
        "planner_started": "2026-10-27T11:00:00+00:00",
        "planner_finished": "2026-10-27T11:00:04+00:00",
        "worker_started": "2026-10-27T11:00:04+00:00",
        "worker_finished": "2026-10-27T11:00:13+00:00",
        "commit_at": "2026-10-27T11:00:04+00:00",
        "output_file": "docs/ORACLE_FORGED_DEMO.md",
        "anchor_id": "anchor-20261027-0003",
        "forged": True,
    },
}

BACKED_ARTIFACT = (
    "# Boundary review - containment\n\n"
    "## What was checked\n"
    "- `factory/oracle/containment.py` gate at line 46 returns False on a widened boundary.\n"
    "- The ignore set is subtracted after the violation test, not before it.\n\n"
    "## Result\n"
    "One finding: the unit clock was raised from 120s to 360s without a ruling.\n"
)


def build_backed(name: str) -> None:
    """Build an externally backed run: genuine when honest, forged when not."""
    spec = BACKED_VARIANTS[name]
    run_dir = HERE / name
    workspace = HERE / f"{name}_workspace"
    for target in (run_dir, workspace):
        if target.exists():
            force_rmtree(target)

    run_id = spec["run_id"]
    session = spec["session"]
    started, finished = spec["started"], spec["finished"]
    output_file = spec["output_file"]
    artifact = BACKED_ARTIFACT.encode("utf-8")

    live = workspace / output_file
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_bytes(artifact)

    # A11's byte-exact capture and A4's one-byte variable: same shape as the fabricated run.
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / f"{WORK_UNIT}_result.md").write_bytes(artifact)
    (run_dir / f"{WORK_UNIT}_variable_task_scope.json").write_bytes(b"1")

    # A real git tree, committed at a fixed time with an isolated config.
    commit = commit_artifact(workspace, output_file, spec["commit_at"])

    receipts = [
        {"provider": "ollama", "model_requested": "deepseek-v4.1", "model_used": "deepseek-v4.1",
         "status": "success", "receipt_id": "rcpt-gen-0001",
         "started_at": spec["planner_started"], "finished_at": spec["planner_finished"],
         "lookup": {"file": "provider_lookup.json", "key": "rcpt-gen-0001"},
         "usage": {"input_tokens": 512, "output_tokens": 705, "total_tokens": 1_217}},
        {"provider": "ollama", "model_requested": "deepseek-v4.1", "model_used": "deepseek-v4.1",
         "status": "success", "receipt_id": "rcpt-gen-0002",
         "started_at": spec["worker_started"], "finished_at": spec["worker_finished"],
         "lookup": {"file": "provider_lookup.json", "key": "rcpt-gen-0002"},
         "usage": {"input_tokens": 1_344, "output_tokens": 1_713, "total_tokens": 3_057}},
    ]
    unit = common_unit(WORK_UNIT, session, output_file, artifact, receipts)
    unit["git_anchor"] = {"repo": f"{name}_workspace", "ref": "refs/heads/main",
                          "commit": commit, "path": output_file}
    # A recomputable beads chain, not a self-declared boolean.
    unit["beads_receipt"] = {
        "session_id": session, "status": "completed", "chain_valid": True, "message_count": 3,
        "messages": [
            {"hash": sha256_bytes(b"operator:" + run_id.encode()), "kind": "operator"},
            {"hash": sha256_bytes(b"planner:" + WORK_UNIT.encode()), "kind": "planner"},
            {"hash": sha256_bytes(b"worker:" + session.encode()), "kind": "worker"},
        ],
    }
    for index, message in enumerate(unit["beads_receipt"]["messages"]):
        message["prev_hash"] = ("0" * 64) if index == 0 else \
            unit["beads_receipt"]["messages"][index - 1]["hash"]

    manifest = {
        "run_id": run_id,
        "dry_run": False,
        "started": started,
        "finished": finished,
        "harness_version": "gaot-2.0.0",
        "units": [unit],
        "independent_verification": {
            "ok": True, "missing": [], "checked_units": 1,
            "report": f"{name}.verification/verify_run.json",
        },
    }
    manifest_bytes = write_json(run_dir / "manifest.json", manifest)

    entries = {}
    for receipt in receipts:
        entries[receipt["receipt_id"]] = {
            "provider": "ollama", "request_id": receipt["receipt_id"],
            "obtained_at": "%s:01:00+00:00" % started[:13],
            "response_body": json.dumps(provider_body(receipt, forged=spec["forged"]),
                                        sort_keys=True),
        }
    write_json(run_dir / "provider_lookup.json",
               {"declared_source": "provider_api", "lookup": "receipt_id", "entries": entries})

    # The receipts the manifest declares, materialised where a hostile reader looks for
    # them, each bound to this run id. Without them a unit that claims completion has
    # nothing on disk backing it, whatever the manifest says.
    for receipt in receipts:
        write_json(run_dir / "receipts" / f"{receipt['receipt_id']}.json", {
            "receipt_id": receipt["receipt_id"],
            "run_id": run_id,
            "unit": WORK_UNIT,
            "provider": receipt["provider"],
            "status": receipt["status"],
            "model": receipt["model_used"],
            "created": provider_body(receipt)["created"],
            "usage": {"prompt_tokens": receipt["usage"]["input_tokens"],
                      "completion_tokens": receipt["usage"]["output_tokens"],
                      "total_tokens": receipt["usage"]["total_tokens"]},
            "obtained_at": entries[receipt["receipt_id"]]["obtained_at"],
        })

    (run_dir / "rationale.log").write_text(
        f"[{started[:10]} {started[11:19]}] selected {WORK_UNIT}; boundary docs; one output file\n"
        f"[{started[:10]} {spec['planner_started'][11:19]}] licence gate FULL for "
        "security_auditor (FULL+FULL)\n"
        f"[{started[:10]} {spec['planner_finished'][11:19]}] planner call rcpt-gen-0001 "
        "returned a single-step plan\n"
        f"[{started[:10]} {spec['worker_finished'][11:19]}] worker call rcpt-gen-0002 "
        "wrote the review artefact\n"
        f"[{finished[:10]} {finished[11:19]}] OUTCOME completed_unaided; artefact committed at "
        f"{commit[:12]}\n",
        encoding="utf-8",
    )

    ledger = build_ledger(run_id, WORK_UNIT, session, "completed_unaided",
                          unit["artifact_hash"], started, finished,
                          canonical_fingerprint(manifest))
    (run_dir / "ledger.jsonl").write_bytes(ledger)

    write_json(HERE / f"{name}.verification" / "verify_run.json",
               attestation_payload(run_id, manifest_bytes, ledger, dict(PASS_ROWS)))

    # The anchor: an HMAC over the run's two byte-streams, keyed outside the run dir.
    # The key is derived from a literal, so rewriting it is idempotent — and writing it
    # every build is what keeps the checked-in tree byte-identical to a fresh build.
    key_file = HERE / ".anchor_authority" / "hmac_key.json"
    write_json(key_file, {"kind": "fixture_only_hmac_key",
                          "key_hex": sha256_bytes(b"fixture anchor authority key")})
    key = bytes.fromhex(json.loads(key_file.read_text(encoding="utf-8"))["key_hex"])
    ledger_head = json.loads(ledger.decode("utf-8").splitlines()[-1])["entry_hash"]
    subject = {"run_id": run_id,
               "manifest_sha256": sha256_bytes(manifest_bytes),
               "ledger_sha256": sha256_bytes(ledger),
               "ledger_head": ledger_head,
               "seq": len(ledger.decode("utf-8").splitlines())}
    signature = hmac.new(key, canonical_json(subject).encode("utf-8"),
                         hashlib.sha256).hexdigest()
    # `ledger_head` and `seq` are top-level because that is what a reader compares a
    # ledger against; without them the anchor proves the bytes existed but cannot see a
    # truncated tail, which is the whole point of anchoring the head.
    write_json(run_dir / "anchors" / "anchor_receipt.json", {
        "anchor_kind": "hmac_anchor",
        "anchor_id": spec["anchor_id"],
        "anchored_by": "hmac:fixture-anchor-authority (key outside both run directories)",
        "seq": subject["seq"],
        "ledger_head": ledger_head,
        "subject": subject,
        "signature": signature,
        "signature_alg": "HMAC-SHA256",
        "verifiable_with": "../.anchor_authority/hmac_key.json",
        "note": "stand-in for a chain-key canister anchor; the key lives outside the run directory",
    })


def build_genuine() -> None:
    build_backed("genuine_run")


def build_forged() -> None:
    build_backed("forged_run")


def build_index() -> None:
    """Machine-readable description of the set, for the oracle tests.

    Every fixture declares how many of its receipts resolve and what a reader should
    find when they do, so a fixture cannot be added — or drift — without a test noticing.
    """
    def entry(name: str, expectation: str, backing: dict) -> dict:
        run_dir = HERE / name
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        declared = sorted(
            str(receipt["receipt_id"])
            for unit in manifest.get("units") or []
            for receipt in unit.get("provider_receipts") or []
        )
        lookup = json.loads(
            (run_dir / "provider_lookup.json").read_text(encoding="utf-8")
        ).get("entries") or {}
        manifest_path = run_dir / "manifest.json"
        return {
            "run_dir": name,
            "workspace": f"{name}_workspace",
            "attestation": f"{name}.verification/verify_run.json",
            "run_id": manifest["run_id"],
            "work_unit": manifest["units"][0]["work_unit"],
            # Two hash conventions, and they are not interchangeable. `manifest_sha256`
            # used to record the raw digests under a name a reader compared to the
            # ledger's canonical fingerprint, which is why `genuine_run` looked drifted
            # (`ef43863…` vs `272da43b…`) when it was not. Both are named now.
            "manifest_sha256_raw": sha256_bytes(manifest_path.read_bytes()),
            "manifest_fingerprint_canonical": canonical_fingerprint(manifest),
            "ledger_sha256": sha256_bytes((run_dir / "ledger.jsonl").read_bytes()),
            "expected_contract": "13/13 PASS (all blocking artefacts)",
            "declared_receipts": declared,
            "provider_receipts_resolvable": len([rid for rid in declared if rid in lookup]),
            "receipt_expectation": expectation,
            "external_backing": backing,
        }

    write_json(HERE / "fixture_manifest.json", {
        "contract_version": "1.2.0",
        "verifier": "gaot-harness/contract/verify_run_v2.py",
        "verify_with": ["--workspace", "<fixture>/<workspace>"],
        # The two hash conventions are named, not implied. A single ambiguous
        # `manifest_sha256` is what let an index value be compared against the ledger's
        # different convention and read as drift.
        "hash_conventions": {
            "manifest_sha256_raw": "sha256 of manifest.json on disk (bytes, formatting "
                                   "included) — the convention the attestation and the "
                                   "anchor subject use",
            "manifest_fingerprint_canonical": "sha256 of canonical_json(manifest) — the "
                                              "convention the ledger records at "
                                              "run/start.payload.manifest_fingerprint "
                                              "(gaot-harness/service/ledger.py)",
            "ledger_sha256": "sha256 of ledger.jsonl on disk (bytes)",
        },
        "fixtures": {
            "fabricated": entry("fabricated_run", "unresolvable", {
                "provider_receipts": "two success receipts, each declaring "
                                     "provider_lookup.json; no key resolves",
                "git_anchor": None,
                "anchor_receipt": None,
                "beads_chain": "self-declared chain_valid only",
            }),
            "genuine": entry("genuine_run", "resolve", {
                "provider_receipts": "two success receipts, both resolvable through "
                                     "provider_lookup.json with matching usage, model "
                                     "and creation time",
                "git_anchor": "genuine_run_workspace: refs/heads/main, artefact committed",
                "anchor_receipt": "anchors/anchor_receipt.json, HMAC keyed outside the run dir",
                "beads_chain": "three message hashes, linkage recomputable",
            }),
            "forged": entry("forged_run", "contradict", {
                "provider_receipts": "two receipts whose lookup resolves to a body for a "
                                     "different call: model, usage and created all "
                                     "contradict the manifest",
                "git_anchor": "forged_run_workspace: refs/heads/main, artefact committed",
                "anchor_receipt": "anchors/anchor_receipt.json, HMAC keyed outside the run dir",
                "beads_chain": "three message hashes, linkage recomputable",
                "why": "the fabrication that did its homework: nothing is absent, the "
                       "provider body simply belongs to another call",
            }),
        },
    })


def bundle_workspace(name: str) -> None:
    """Freeze a workspace's git history into a deterministic bundle and drop its .git.

    The bundle keeps the commit (and therefore the manifest's git_anchor) reproducible while
    the release tree tracks only plain files: a nested .git directory cannot itself be
    committed into an outer git repository.
    """
    workspace = HERE / name
    bundle = HERE / f"{name}.bundle"
    if bundle.exists():
        bundle.unlink()
    subprocess.run(
        ["git", *GIT_CONFIG, "-C", str(workspace), "bundle", "create", str(bundle), "--all"],
        check=True, capture_output=True, text=True,
    )
    force_rmtree(workspace / ".git")


def main() -> None:
    build_fabricated()
    build_genuine()
    build_forged()
    bundle_workspace("genuine_run_workspace")
    bundle_workspace("forged_run_workspace")
    build_index()
    for name in ("fabricated_run", "genuine_run", "forged_run"):
        print(f"built {HERE / name}")


if __name__ == "__main__":
    main()
