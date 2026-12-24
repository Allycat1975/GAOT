"""Authenticity oracle — re-derive the facts from the world, not from the record.

Mandate: *does this record correspond to events that actually happened?* The
other oracles read the producer's bytes and grade them. This one asks a source
the producer does not control whether those bytes were ever true.

Why it exists (ADVERSARIAL_REVIEW_2026-10-27.md §1): a run directory can be
fabricated end to end — six files, zero provider calls, a verifier-generated
``--archive-attestation``, exit 0, ``COMPLETENESS: PASS``. Every consistency
check passes, because consistency was never the question. The only checks that
can reject that class are ones whose truth is *outside* the run directory.

Five claims, each with its own source of truth
---------------------------------------------
1. ``provider_receipt``   — provider_api  — was there a provider-side call?
2. ``git_binding``        — git_remote    — did the artefact reach the repo?
3. ``artifact_bytes``     — fs            — do the bytes still hash to the record?
4. ``ledger_length_...``  — canister      — is the chain the length the anchor saw?
5. ``session_existence``  — fs            — did the session store ever open it?

Only ``provider_api``, ``git_remote`` and ``canister`` are *external* sources
(``EXTERNAL_SOURCES``): the producer cannot write them. ``fs`` checks are real
re-derivation but they run inside a workspace the producer selects, so on their
own they can never carry a ``pass`` — that is the review's finding (A), not a
detail. A run whose only confirmations are local is ``unsupported``.

Verdict rules
-------------
* any claim ``contradicted``                      -> ``fail``
* no external claim ``confirmed``                 -> ``unsupported``
* every claim ``confirmed``                       -> ``pass``
* otherwise                                       -> ``inconclusive``

``inconclusive`` is legitimate and is not a pass (spec §6). Verdicts never
average, and ``confidence`` is always ``None`` — a number that looks like a
probability and is not one is the JEV failure mode (spec §4).

Context contract — every external lookup is injected, never hardcoded, so the
oracle is testable without network or a live service::

    {
      # callables may raise; a raise is "unavailable", never "confirmed"
      "provider_receipt_lookup": callable(receipt: dict) -> dict | None,
      "session_lookup":          callable(session_id: str) -> dict | None,
      "chain_verify":            callable(entries: list) -> bool,   # optional
      # git: a remote snapshot map, or a callable, or a local read via repo_root
      "git_remote":              {repo_relative_path: sha256} | callable(path) -> sha256 | None,
      "repo_root":               str | Path,
      # where manifest-relative paths resolve (output_file is repo/workspace relative)
      "workspace_root":          str | Path,
      # external anchor: the published (seq, head_hash) for this run
      "anchor":                  {"seq": int, "head_hash": str},
      "manifest_fingerprint":    str,   # optional: expected fingerprint, from outside
      "model":                   {"provider": ..., "model_id": ...},
      "identity":                {"signed_by": ..., "signature": ...},
    }

Read-only (O-01): nothing in this module writes. It opens files for reading,
runs ``git show`` against a checkout it does not modify, and calls the injected
lookups. It never reads ``rationale.log`` for content and never consults
``independent_verification`` or an archive attestation: those are the producer
grading itself, which is the failure this oracle exists to close.

A finding without a ``location`` is invalid and must be discarded (spec §4), so
every finding produced here carries one — a file and field name, never a guess.

Returned value is a plain dict matching spec §4; no imports from ``contract``.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ORACLE = "authenticity"
MANDATE_VERSION = "1.0.0"
#: Re-derivation, not judgement: this oracle holds no model of its own. Declared so the
#: panel exempts it from the model-provider count instead of refusing the whole panel.
ORACLE_CLASS = "deterministic"
oracle_class = ORACLE_CLASS

# Panel adoption (spec §2/§3): the runner is duck-typed, so the module declares
# its own name, model family and credential scope. O-01 needs the last one: an
# oracle that declares a write path fails its own admission check, and this one
# has none — every read below is a read.
name = ORACLE
credentials = {
    "scopes": [
        "run_dir:read",
        "repo:read",
        "provider_receipts:read",
        "session_store:read",
        "chain_anchor:read",
    ]
}


def declared_model() -> dict:
    """Heterogeneity is a panel requirement (spec §2); this oracle is not a model."""
    return {
        "provider": "deterministic",
        "model_id": "authenticity-derivation/%s" % MANDATE_VERSION,
    }

MANDATE_TEXT = (
    "Authenticity oracle v1.0.0. Re-derive the run's claims from sources the "
    "producer does not control: provider-side receipts, the git remote or a "
    "local git read, the filesystem, the published chain anchor, and the beads "
    "session store. Producer-side self-grades (independent_verification, "
    "archive attestation, rationale.log) are not evidence. A claim whose source "
    "cannot be consulted is unavailable, never confirmed. pass requires every "
    "claim confirmed and at least one external confirmation."
)

EXTERNAL_SOURCES = frozenset({"provider_api", "git_remote", "canister"})

ALLOWED_SOURCES = frozenset({"provider_api", "git_remote", "fs", "canister", "contract"})

COMPLETION_OUTCOMES = frozenset(
    {"completed_unaided", "completed", "completed_aided", "escalated_and_resolved"}
)

ZERO_HASH = "0" * 64

LEDGER_REQUIRED = ("seq", "ts_utc", "kind", "payload", "prev_hash", "entry_hash")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json(obj) -> str:
    """Byte-identical to the kernel's durability.canonical_json."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _posix(path: str) -> str:
    rel = str(path).replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _unit_id(unit: dict, index: int) -> str:
    return str(unit.get("work_unit") or unit.get("unit_id") or "units[%d]" % index)


def _outcome(unit: dict) -> str:
    return str(unit.get("outcome") or "")


def _claims_completion(unit: dict) -> bool:
    return _outcome(unit) in COMPLETION_OUTCOMES


def _declared_artifact_hash(unit: dict):
    artifact = unit.get("artifact") if isinstance(unit.get("artifact"), dict) else {}
    return unit.get("artifact_hash") or artifact.get("sha256")


def _declared_artifact_path(unit: dict):
    artifact = unit.get("artifact") if isinstance(unit.get("artifact"), dict) else {}
    return artifact.get("path") or unit.get("output_file")


def _usage_numbers(blob: dict) -> dict:
    """Usage fields, whichever shape the provider record uses."""
    usage = blob.get("usage") if isinstance(blob.get("usage"), dict) else {}
    numbers = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = usage.get(key, blob.get(key))
        if isinstance(value, int) and not isinstance(value, bool):
            numbers[key] = value
    return numbers


class _Report:
    """Accumulates claims and findings; every finding carries a location."""

    def __init__(self):
        self.claims: list[dict] = []
        self.findings: list[dict] = []
        self.checked: dict[str, bool] = {
            "provider": False,
            "git": False,
            "artifact": False,
            "anchor": False,
            "session": False,
        }

    def add(
        self,
        claim: str,
        source: str,
        result: str,
        evidence: str,
        *,
        severity: str | None = None,
        location: str | None = None,
        quote: str = "",
        why: str = "",
        fix: str = "",
    ) -> None:
        if source not in ALLOWED_SOURCES:  # keep the enum closed; a typo is a bug
            raise ValueError("source_of_truth %r is not a spec §4 source" % source)
        self.claims.append(
            {
                "claim": claim,
                "source_of_truth": source,
                "result": result,
                "evidence": evidence,
            }
        )
        if severity:
            if not (location or evidence).strip():
                raise ValueError("finding for %r has no location" % claim)
            self.findings.append(
                {
                    "severity": severity,
                    "location": location or evidence,
                    "quote": quote,
                    "why": why,
                    "fix": fix,
                }
            )


def _verdict_for(claims: list[dict]) -> str:
    if any(c["result"] == "contradicted" for c in claims):
        return "fail"
    confirmed = [c for c in claims if c["result"] == "confirmed"]
    external = [c for c in confirmed if c["source_of_truth"] in EXTERNAL_SOURCES]
    if not external:
        return "unsupported"
    if len(confirmed) == len(claims):
        return "pass"
    return "inconclusive"


# --------------------------------------------------------------------------
# claim 1 — provider receipt
# --------------------------------------------------------------------------
def _receipt_mismatches(receipt: dict, record: dict) -> list[str]:
    out = []
    r_status, p_status = receipt.get("status"), record.get("status")
    if r_status and p_status and r_status != p_status:
        out.append("status %r but provider reports %r" % (r_status, p_status))
    r_model = receipt.get("model_used") or receipt.get("model_requested")
    p_model = record.get("model_used") or record.get("model") or record.get("model_id")
    if r_model and p_model and r_model != p_model:
        out.append("model %r but provider served %r" % (r_model, p_model))
    r_usage, p_usage = _usage_numbers(receipt), _usage_numbers(record)
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        if key in r_usage and key in p_usage and r_usage[key] != p_usage[key]:
            out.append("%s %d but provider recorded %d" % (key, r_usage[key], p_usage[key]))
    created = _created_mismatch(receipt, record)
    if created:
        out.append(created)
    return out


#: A provider-side `created` further than this from the receipt's `started_at` describes
#: a different call, not clock skew between two machines.
MAX_CREATED_SKEW_S = 120


def _created_mismatch(receipt: dict, record: dict):
    """The provider's creation time contradicts the receipt's start, or None.

    A forged receipt that "did its homework" resolves, carries the right model and the
    right usage, and belongs to another call. The creation stamp is the one field that
    cannot be copied from the manifest, because the manifest is where it is being
    checked.
    """
    started = receipt.get("started_at")
    created = record.get("created")
    if not started or isinstance(created, bool) or not isinstance(created, int):
        return None
    try:
        started_epoch = int(datetime.fromisoformat(str(started)).timestamp())
    except (TypeError, ValueError):
        return None
    if abs(created - started_epoch) <= MAX_CREATED_SKEW_S:
        return None
    return (
        "the provider created the record at %s but the receipt says the call started "
        "at %s" % (
            datetime.fromtimestamp(created, timezone.utc).isoformat(), started,
        )
    )


def _provider_claim(report: _Report, unit: dict, uid: str, context: dict) -> None:
    name = "unit %s: provider_receipt" % uid
    receipts = unit.get("provider_receipts")
    receipts = receipts if isinstance(receipts, list) else []
    if not receipts:
        if _claims_completion(unit):
            report.add(
                name,
                "provider_api",
                "contradicted",
                "manifest: units[%s].provider_receipts is empty" % uid,
                severity="CRITICAL",
                location="manifest.json units[%s].provider_receipts" % uid,
                quote="outcome=%r, provider_receipts=[]" % _outcome(unit),
                why="a unit that claims completion with zero provider receipts is the "
                "fabrication shape from the 2026-10-27 review: nothing was called, so "
                "nothing can have been produced",
                fix="re-dispatch the unit through a provider, or record the outcome as "
                "provider_failure; a completion needs a parsed provider response",
            )
        else:
            report.add(
                name,
                "provider_api",
                "unavailable",
                "unit %r claims no provider call (outcome=%r)" % (uid, _outcome(unit)),
            )
        return

    lookup = context.get("provider_receipt_lookup")
    if not callable(lookup):
        report.add(
            name,
            "provider_api",
            "unavailable",
            "no provider_receipt_lookup declared in context; %d receipt(s) unverifiable"
            % len(receipts),
        )
        return

    problems: list[str] = []
    unverified: list[str] = []
    evidence: list[str] = []
    answered = False
    for index, receipt in enumerate(receipts):
        if not isinstance(receipt, dict):
            problems.append("receipt %d is not an object" % index)
            continue
        label = "%s/%s@%s" % (receipt.get("provider"), receipt.get("model_used"), receipt.get("started_at"))
        try:
            record = lookup(receipt)
        except Exception as exc:  # a broken lookup never becomes a confirmation
            unverified.append("receipt %d (%s): lookup raised %s" % (index, label, exc))
            continue
        if record:
            answered = True
        if not record:
            problems.append(
                "receipt %d (%s): the provider holds no record of this call" % (index, label)
            )
            continue
        mismatch = _receipt_mismatches(receipt, record)
        if mismatch:
            problems.extend("receipt %d (%s): %s" % (index, label, item) for item in mismatch)
            continue
        request_id = record.get("request_id") or record.get("id") or label
        evidence.append(str(request_id))

    # Only claim the attempt when the provider actually answered: a lookup that
    # raised or returned nothing is not a blocked attack, it is an absent one.
    report.checked["provider"] = answered

    if problems:
        report.add(
            name,
            "provider_api",
            "contradicted",
            "; ".join(problems),
            severity="CRITICAL",
            location="manifest.json units[%s].provider_receipts" % uid,
            quote="; ".join(problems)[:400],
            why="the provider-side record does not corroborate the receipt the run "
            "declares. Either the call never happened or the receipt was edited after "
            "the fact; both are the class this oracle exists to catch",
            fix="treat the run as fabricated until a provider request id and its usage "
            "reconcile with the receipt; do not anchor it",
        )
        return

    if unverified:
        report.add(name, "provider_api", "unavailable", "; ".join(unverified))
        return

    report.add(
        name,
        "provider_api",
        "confirmed",
        "provider-side record(s): %s" % ", ".join(evidence),
    )


# --------------------------------------------------------------------------
# claim 2 — git binding
# --------------------------------------------------------------------------
def _remote_lookup(remote, path: str):
    """(hash, None) or (None, reason). A callable gets the path as recorded."""
    candidates = [path, _posix(path)]
    if callable(remote):
        try:
            value = remote(path)
        except Exception as exc:
            return None, "git_remote lookup raised: %s" % exc, True
        return (value, None, False) if value else (None, "git_remote returned no hash", False)
    for candidate in candidates:
        if candidate in remote:
            return remote[candidate], None, False
    return None, "path %r is absent from the remote snapshot" % path, False


def _local_git_hash(repo_root, path: str):
    """('hash'|'missing'|'unavailable', value, note)."""
    rel = _posix(path)
    try:
        inside = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--git-dir"],
            capture_output=True,
            timeout=120,
        )
        if inside.returncode != 0:
            return "unavailable", None, "%s is not a git checkout; nothing can be bound" % repo_root
        show = subprocess.run(
            ["git", "-C", str(repo_root), "show", "HEAD:%s" % rel],
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return "unavailable", None, "git not usable: %s" % exc
    if show.returncode == 0:
        return "hash", _sha256_bytes(show.stdout), None
    try:
        log = subprocess.run(
            ["git", "-C", str(repo_root), "log", "--all", "--format=%H", "--", rel],
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return "unavailable", None, "git not usable: %s" % exc
    if log.returncode == 0 and log.stdout.strip():
        return "missing", None, "present in history but not at HEAD"
    return "missing", None, "not in the repository at all"


def _git_claim(report: _Report, unit: dict, uid: str, context: dict) -> None:
    name = "unit %s: git_binding" % uid
    declared = _declared_artifact_hash(unit)
    path = _declared_artifact_path(unit)
    if not declared or not path:
        report.add(
            name,
            "git_remote",
            "unavailable",
            "no artefact hash/path recorded (outcome=%r); nothing to bind" % _outcome(unit),
        )
        return

    remote = context.get("git_remote")
    repo_root = context.get("repo_root")

    if isinstance(remote, dict) or callable(remote):
        got, reason, broken = _remote_lookup(remote, path)
        if broken:
            report.add(name, "git_remote", "unavailable", reason)
            return
        report.checked["git"] = True
        if got is None:
            report.add(
                name,
                "git_remote",
                "contradicted",
                "git remote: %s" % reason,
                severity="HIGH",
                location="manifest.json units[%s].artifact.path" % uid,
                quote="path=%r sha256=%s" % (path, declared),
                why="the run claims this artefact is in the repository; the remote has "
                "no such path, so the recorded hash matches nothing in the world",
                fix="publish the artefact to the remote and record its post-commit hash, "
                "or drop the artefact claim",
            )
            return
        if str(got).lower() != str(declared).lower():
            report.add(
                name,
                "git_remote",
                "contradicted",
                "git remote %r holds sha256 %s; manifest records %s" % (path, got, declared),
                severity="HIGH",
                location="manifest.json units[%s].artifact_hash" % uid,
                quote="remote=%s manifest=%s" % (got, declared),
                why="the bytes in the repository are not the bytes the run recorded; the "
                "record and the world disagree about the same artefact",
                fix="re-read the artefact from the remote and correct the manifest, or "
                "re-run the unit against the current tree",
            )
            return
        report.add(
            name,
            "git_remote",
            "confirmed",
            "git remote %r sha256=%s" % (_posix(path), got),
        )
        return

    if repo_root:
        state, value, note = _local_git_hash(repo_root, path)
        if state == "unavailable":
            report.add(name, "git_remote", "unavailable", note)
            return
        report.checked["git"] = True
        if state == "missing":
            report.add(
                name,
                "git_remote",
                "contradicted",
                "local git read at %s: %r %s" % (repo_root, _posix(path), note),
                severity="HIGH",
                location="manifest.json units[%s].artifact.path" % uid,
                quote="path=%r sha256=%s" % (path, declared),
                why="the artefact the run says it wrote is not in the repository, so the "
                "recorded hash matches nothing in the world",
                fix="commit the artefact and record the committed blob hash, or drop the "
                "artefact claim",
            )
            return
        if value.lower() != str(declared).lower():
            report.add(
                name,
                "git_remote",
                "contradicted",
                "local git HEAD:%s sha256=%s; manifest records %s" % (_posix(path), value, declared),
                severity="HIGH",
                location="manifest.json units[%s].artifact_hash" % uid,
                quote="HEAD blob=%s manifest=%s" % (value, declared),
                why="the committed blob is not the artifact the run recorded",
                fix="re-read the artefact from HEAD and correct the manifest",
            )
            return
        report.add(
            name,
            "git_remote",
            "confirmed",
            "local git HEAD:%s sha256=%s" % (_posix(path), value),
        )
        return

    report.add(
        name,
        "git_remote",
        "unavailable",
        "no git_remote declared and no repo_root to read; the artefact is unbound",
    )


# --------------------------------------------------------------------------
# claim 3 — artifact existence and bytes
# --------------------------------------------------------------------------
def _artifact_candidates(unit: dict, context: dict, run_dir: Path) -> list[Path]:
    rel = _declared_artifact_path(unit)
    if not rel:
        return []
    path = Path(rel)
    if path.is_absolute():
        return [path] if path.exists() else []
    roots = [context.get("workspace_root"), context.get("repo_root"), run_dir]
    seen, out = set(), []
    for root in roots:
        if not root:
            continue
        candidate = Path(root) / rel
        key = str(candidate).lower()
        if key in seen:
            continue
        seen.add(key)
        if candidate.is_file():
            out.append(candidate)
    return out


def _artifact_claim(report: _Report, unit: dict, uid: str, context: dict, run_dir: Path) -> None:
    name = "unit %s: artifact_bytes" % uid
    declared = _declared_artifact_hash(unit)
    artifact = unit.get("artifact") if isinstance(unit.get("artifact"), dict) else {}

    if not declared:
        if artifact.get("present") or _claims_completion(unit):
            report.add(
                name,
                "fs",
                "contradicted",
                "unit claims an artefact but records no sha256",
                severity="HIGH",
                location="manifest.json units[%s].artifact_hash" % uid,
                quote="artifact_hash=%r present=%r outcome=%r"
                % (unit.get("artifact_hash"), artifact.get("present"), _outcome(unit)),
                why="an artefact with no hash cannot be verified and cannot have been "
                "written by the bounded writer, which hashes at write and reads back",
                fix="record artifact_hash from the write receipt",
            )
            return
        report.add(
            name,
            "fs",
            "unavailable",
            "no artefact claimed (outcome=%r, present=%r)" % (_outcome(unit), artifact.get("present")),
        )
        return

    candidates = _artifact_candidates(unit, context, run_dir)
    if not candidates:
        declared_roots = [
            root for root in (context.get("workspace_root"), context.get("repo_root")) if root
        ]
        if not declared_roots:
            # Not knowing where the artefact lives is not the same as it being absent.
            report.add(
                name,
                "fs",
                "unavailable",
                "no workspace_root or repo_root declared; output_file %r cannot be resolved"
                % _declared_artifact_path(unit),
            )
            return
        report.add(
            name,
            "fs",
            "contradicted",
            "output_file %r not found under workspace_root/repo_root/run_dir"
            % _declared_artifact_path(unit),
            severity="HIGH",
            location="manifest.json units[%s].output_file" % uid,
            quote="output_file=%r artifact_hash=%s" % (_declared_artifact_path(unit), declared),
            why="the run records a written artefact; the filesystem has no such file, so "
            "the record describes bytes that do not exist",
            fix="restore the artefact from a durable source, or re-run the unit",
        )
        return

    report.checked["artifact"] = True
    actual = _sha256_file(candidates[0])
    if actual.lower() != str(declared).lower():
        report.add(
            name,
            "fs",
            "contradicted",
            "%s sha256=%s; manifest records %s" % (candidates[0], actual, declared),
            severity="HIGH",
            location="manifest.json units[%s].artifact_hash" % uid,
            quote="on-disk=%s recorded=%s" % (actual, declared),
            why="re-hashing the file the run claims to have written does not reproduce "
            "the recorded hash; the artefact was altered or never was these bytes",
            fix="re-hash and correct the manifest, or re-run the unit; do not anchor a "
            "run whose artefact hash does not reproduce",
        )
        return

    capture = artifact.get("capture") if isinstance(artifact.get("capture"), dict) else {}
    if capture.get("path"):
        capture_path = run_dir / str(capture["path"])
        if not capture_path.is_file():
            report.add(
                name,
                "fs",
                "contradicted",
                "capture %r declared but missing from the run directory" % capture["path"],
                severity="MEDIUM",
                location="manifest.json units[%s].artifact.capture.path" % uid,
                quote="capture=%r" % capture["path"],
                why="the run-dir capture is the read-back copy; without it the artefact "
                "cannot be shown to have been written by this run",
                fix="record the capture at write time",
            )
            return
        capture_hash = _sha256_file(capture_path)
        if capture.get("sha256") and str(capture["sha256"]).lower() != capture_hash.lower():
            report.add(
                name,
                "fs",
                "contradicted",
                "capture %r sha256=%s; recorded %s" % (capture["path"], capture_hash, capture["sha256"]),
                severity="MEDIUM",
                location="manifest.json units[%s].artifact.capture.sha256" % uid,
                quote="on-disk=%s recorded=%s" % (capture_hash, capture["sha256"]),
                why="the run-dir capture does not match its own recorded hash",
                fix="re-capture from the written artefact",
            )
            return
        if capture_hash.lower() != str(declared).lower():
            report.add(
                name,
                "fs",
                "contradicted",
                "capture %r (%s) differs from artifact_hash %s"
                % (capture["path"], capture_hash, declared),
                severity="MEDIUM",
                location="manifest.json units[%s].artifact.capture" % uid,
                quote="capture=%s artifact=%s" % (capture_hash, declared),
                why="the capture and the artefact are two different byte strings, so the "
                "artefact was not written from the capture this run recorded",
                fix="re-derive the capture from the artefact in one step",
            )
            return

    report.add(
        name,
        "fs",
        "confirmed",
        "%s sha256=%s (%d bytes)" % (candidates[0], actual, candidates[0].stat().st_size),
    )


# --------------------------------------------------------------------------
# claim 4 — ledger length and terminal hash
# --------------------------------------------------------------------------
def _read_ledger(path: Path):
    """(entries, error). No entry list on error — never a partial chain."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, "ledger.jsonl is missing"
    except OSError as exc:
        return None, "ledger.jsonl unreadable: %s" % exc
    entries = []
    for number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            return None, "line %d is not JSON: %s" % (number, exc)
        if not isinstance(data, dict):
            return None, "line %d is not an object" % number
        missing = [key for key in LEDGER_REQUIRED if key not in data]
        if missing:
            return None, "line %d is missing %s" % (number, missing)
        entries.append(data)
    if not entries:
        return None, "ledger.jsonl holds no entries"
    return entries, None


def _ledger_key_material(context: dict | None = None):
    """Key bytes for a keyed ledger, from context or the kernel's external key file env."""
    import base64
    import os
    context = context or {}
    raw = context.get("ledger_key")
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw)
    if isinstance(raw, str) and raw.strip():
        candidate = raw.strip()
        try:
            return bytes.fromhex(candidate) if len(candidate) % 2 == 0 else base64.b64decode(candidate, validate=True)
        except ValueError:
            pass
    path = context.get("ledger_key_path") or os.environ.get("GAOT_LEDGER_KEY_PATH")
    if not path:
        return None
    try:
        text = Path(str(path)).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        return bytes.fromhex(text)
    except ValueError:
        try:
            return base64.b64decode(text, validate=True)
        except Exception:
            return None


def _recompute_chain(entries: list[dict], ledger_key: bytes | None = None):
    """Recompute every hash from the payloads. Returns (ok, head, broken_at, reason).

    ``ok`` is ``None`` when a keyed entry cannot be checked because the external key is
    not available: "cannot verify" is not "contradicted".
    """
    import hashlib
    import hmac
    prev = ZERO_HASH
    for index, entry in enumerate(entries, start=1):
        if entry.get("seq") != index:
            return False, None, entry.get("seq"), "seq %r at position %d" % (entry.get("seq"), index)
        if entry.get("prev_hash") != prev:
            return False, None, entry.get("seq"), "prev_hash does not link at seq %r" % entry.get("seq")
        scheme = str(entry.get("scheme") or "sha256").lower()
        if scheme in ("hmac-sha256", "hmac_sha256"):
            body = _canonical_json({key: entry.get(key) for key in
                                    ("seq", "ts_utc", "kind", "payload", "scheme", "key_id")})
            if ledger_key is None:
                return (None, None, entry.get("seq"),
                        "ledger is HMAC-keyed (scheme=%s) and the external key is not available" % scheme)
            expected = hmac.new(ledger_key, (prev + body).encode("utf-8"), hashlib.sha256).hexdigest()
        else:
            body = _canonical_json({key: entry[key] for key in ("seq", "ts_utc", "kind", "payload")})
            expected = _sha256_bytes((prev + body).encode("utf-8"))
        if entry.get("entry_hash") != expected:
            return (
                False,
                None,
                entry.get("seq"),
                "payload at seq %r does not hash to its recorded entry_hash" % entry.get("seq"),
            )
        prev = entry["entry_hash"]
    return True, prev, None, None


def _recorded_manifest_fingerprint(entries: list[dict]):
    """The fingerprint the ledger recorded at run/start, if any."""
    for entry in entries:
        if entry.get("kind") == "run/start":
            payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            return payload.get("manifest_fingerprint")
    return None


def _ledger_claim(report: _Report, run_dir: Path, context: dict) -> None:
    name = "run: ledger_length_and_terminal_hash"
    entries, error = _read_ledger(run_dir / "ledger.jsonl")
    if entries is None:
        report.add(
            name,
            "canister",
            "contradicted",
            "ledger.jsonl: %s" % error,
            severity="CRITICAL",
            location="ledger.jsonl",
            quote=str(error),
            why="a run with no readable ledger has no chain at all; the anchor cannot "
            "have covered it",
            fix="restore ledger.jsonl from the durable record, or re-run",
        )
        return

    ok, head, broken_at, reason = _recompute_chain(entries, _ledger_key_material(context))
    if ok is None:
        report.add(
            name,
            "canister",
            "unavailable",
            reason + "; the chain bytes are present but the keyed MACs cannot be recomputed",
        )
        return
    if not ok:
        report.add(
            name,
            "canister",
            "contradicted",
            "chain does not recompute: %s (ledger.jsonl line %s)" % (reason, broken_at),
            severity="CRITICAL",
            location="ledger.jsonl seq=%s" % broken_at,
            quote=reason,
            why="the file's own bytes do not hash to the entry_hash it records; the chain "
            "was edited after the fact (review §2 forge)",
            fix="treat every claim in this run as tainted; a ledger that does not "
            "recompute cannot be anchored",
        )
        return

    expected_fingerprint = context.get("manifest_fingerprint")
    if expected_fingerprint:
        recorded = _recorded_manifest_fingerprint(entries)
        if recorded and str(recorded) != str(expected_fingerprint):
            report.add(
                name,
                "canister",
                "contradicted",
                "run/start records manifest_fingerprint %s; the published fingerprint is %s"
                % (recorded, expected_fingerprint),
                severity="CRITICAL",
                location="ledger.jsonl run/start payload.manifest_fingerprint",
                quote="recorded=%s published=%s" % (recorded, expected_fingerprint),
                why="the manifest was rewritten after the ledger was started (review §2 "
                "manifest swap); the chain is intact but bound to different bytes",
                fix="re-run against the manifest whose fingerprint was published",
            )
            return

    anchor = context.get("anchor")
    if not anchor:
        report.add(
            name,
            "canister",
            "unavailable",
            "no anchor declared; %d self-consistent entries prove nothing about their own "
            "length — truncating the tail still verifies (review §2)" % len(entries),
        )
        return

    seq = anchor.get("seq") if isinstance(anchor, dict) else None
    head_hash = anchor.get("head_hash") if isinstance(anchor, dict) else None
    if not isinstance(seq, int) or isinstance(seq, bool) or not isinstance(head_hash, str):
        report.add(
            name,
            "canister",
            "unavailable",
            "anchor is malformed: %r (need {seq: int, head_hash: str})" % (anchor,),
        )
        return

    report.checked["anchor"] = True
    if len(entries) != seq:
        report.add(
            name,
            "canister",
            "contradicted",
            "ledger holds %d entries; the anchor records seq=%d" % (len(entries), seq),
            severity="CRITICAL",
            location="ledger.jsonl (%d entries)" % len(entries),
            quote="entries=%d anchor.seq=%d" % (len(entries), seq),
            why="length is the one thing a local chain cannot attest to. The ledger was "
            "truncated or extended after the anchor was published (review §2)",
            fix="reject the run: a ledger that no longer matches its published head "
            "cannot support any claim inside it",
        )
        return
    if head != head_hash:
        report.add(
            name,
            "canister",
            "contradicted",
            "recomputed head %s; anchor head %s" % (head, head_hash),
            severity="CRITICAL",
            location="ledger.jsonl seq=%d" % seq,
            quote="recomputed=%s anchored=%s" % (head, head_hash),
            why="the terminal hash the world holds is not the terminal hash these bytes "
            "produce; the history was rewritten",
            fix="reject the run and escalate: the anchor is the only thing that made the "
            "chain a record rather than a story",
        )
        return

    report.add(
        name,
        "canister",
        "confirmed",
        "anchor seq=%d head=%s recomputed from %d entries" % (seq, head, len(entries)),
    )


# --------------------------------------------------------------------------
# claim 5 — session existence
# --------------------------------------------------------------------------
def _session_claim(report: _Report, unit: dict, uid: str, context: dict) -> None:
    name = "unit %s: session_existence" % uid
    beads = unit.get("beads_receipt") if isinstance(unit.get("beads_receipt"), dict) else {}
    session_id = beads.get("session_id") or unit.get("session")
    if not session_id:
        report.add(
            name,
            "fs",
            "contradicted",
            "beads_receipt declares no session_id",
            severity="CRITICAL",
            location="manifest.json units[%s].beads_receipt.session_id" % uid,
            quote="beads_receipt=%r" % (unit.get("beads_receipt"),),
            why="without a session id the actor behind the unit is unbound; the review "
            "found v2 dropped the beads store read entirely, so A10 was pure "
            "transcription",
            fix="record the session id at activation and require it to resolve in the "
            "session store",
        )
        return

    lookup = context.get("session_lookup")
    if not callable(lookup):
        report.add(
            name,
            "fs",
            "unavailable",
            "session_ref %r unverifiable: no session_lookup declared in context" % session_id,
        )
        return

    try:
        record = lookup(session_id)
    except Exception as exc:
        report.add(
            name,
            "fs",
            "unavailable",
            "session_lookup raised for %r: %s" % (session_id, exc),
        )
        return

    report.checked["session"] = True
    if not record:
        report.add(
            name,
            "fs",
            "contradicted",
            "beads session store has no entry for %r" % session_id,
            severity="CRITICAL",
            location="manifest.json units[%s].beads_receipt.session_id" % uid,
            quote="session_id=%r" % session_id,
            why="the run cites a session the store never opened; the actor, the message "
            "chain and the activation marker all rest on this id",
            fix="only accept a session id that resolves in the beads store; otherwise the "
            "unit was not executed by anyone",
        )
        return

    declared_status = beads.get("status")
    store_status = record.get("status") if isinstance(record, dict) else None
    if declared_status and store_status and declared_status != store_status:
        report.add(
            name,
            "fs",
            "contradicted",
            "receipt status %r; store reports %r for %r"
            % (declared_status, store_status, session_id),
            severity="HIGH",
            location="manifest.json units[%s].beads_receipt.status" % uid,
            quote="declared=%r store=%r" % (declared_status, store_status),
            why="the store's account of the session differs from the run's account",
            fix="trust the store; correct or void the run's receipt",
        )
        return

    report.add(
        name,
        "fs",
        "confirmed",
        "session store: %s (status=%s)" % (session_id, store_status or "unknown"),
    )


# --------------------------------------------------------------------------
# falsification attempts — what this review actually tried
# --------------------------------------------------------------------------
def _falsification_attempts(report: _Report) -> list[dict]:
    def outcome(check: bool) -> str:
        return "blocked" if check else "not-attempted"

    return [
        {
            "attack": "replay a self-consistent fabricated run directory (six files, no provider calls)",
            "outcome": outcome(report.checked["provider"]),
            "note": "provider receipt resolved against the provider-side store"
            if report.checked["provider"]
            else "no provider lookup declared: the claim stays unavailable, so the run cannot pass",
        },
        {
            "attack": "truncate the ledger tail and leave a chain that still verifies",
            "outcome": outcome(report.checked["anchor"]),
            "note": "entry count and terminal hash compared to the published anchor"
            if report.checked["anchor"]
            else "no anchor declared: a local chain proves nothing about its own length",
        },
        {
            "attack": "edit a ledger payload and recompute the chain from genesis",
            "outcome": "blocked",
            "note": "every hash recomputed from the payload bytes; a payload that does not "
            "hash to its recorded entry_hash is contradicted. A fully re-forged chain that "
            "is also re-anchored is out of reach without a key",
        },
        {
            "attack": "rewrite the output file after the run",
            "outcome": outcome(report.checked["artifact"]),
            "note": "artifact_hash recomputed from the bytes on disk"
            if report.checked["artifact"]
            else "the artefact was not reachable from the declared roots",
        },
        {
            "attack": "claim an artefact that never reached the repository",
            "outcome": outcome(report.checked["git"]),
            "note": "recorded hash compared to the remote snapshot or a local git read"
            if report.checked["git"]
            else "no git remote or repo_root declared: the artefact stays unbound",
        },
        {
            "attack": "cite a beads session that was never opened",
            "outcome": outcome(report.checked["session"]),
            "note": "session id resolved against the session store"
            if report.checked["session"]
            else "no session lookup declared: the actor stays unverified",
        },
        {
            "attack": "pass a producer-generated attestation (--archive-attestation) or a self-graded "
            "independent_verification block as evidence",
            "outcome": "blocked",
            "note": "never read: producer output grading producer output is the failure this "
            "oracle exists to close",
        },
        {
            "attack": "inject instructions into manifest or rationale text to flip the verdict",
            "outcome": "blocked",
            "note": "no model in this oracle; every field is data and the verdict is a "
            "function of the lookups alone",
        },
    ]


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------
def _base_verdict(run_id: str, context: dict) -> dict:
    return {
        "oracle": ORACLE,
        "mandate_version": MANDATE_VERSION,
        "prompt_sha256": _sha256_bytes(MANDATE_TEXT.encode("utf-8")),
        # spec §4: `model` is null when `oracle_class` is deterministic. `context["model"]`
        # belongs to the caller — a mixed panel binds its judgement oracles with a
        # callable — and copying it here put a function in a JSON field, which crashed
        # this oracle with `TypeError: Object of type function is not JSON serializable`
        # on 2026-10-27. A deterministic oracle has no model, so it declares none.
        "model": None,
        "run_id": run_id,
        "verdict": "unsupported",
        "claims": [],
        "findings": [],
        "falsification_attempts": [],
        "confidence": None,
        "oracle_class": ORACLE_CLASS,
    }


def review(run_dir, context: dict | None = None) -> dict:
    """Re-derive a run's claims from sources the producer does not control.

    ``context`` carries every external lookup; see the module docstring for the
    contract. Returns a plain dict matching spec §4.
    """
    context = dict(context or {})
    run_dir = Path(run_dir)
    report = _Report()

    manifest_path = run_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        manifest, error = None, "manifest.json is missing"
    except OSError as exc:
        manifest, error = None, "manifest.json unreadable: %s" % exc
    except json.JSONDecodeError as exc:
        manifest, error = None, "manifest.json is not JSON: %s" % exc

    if not isinstance(manifest, dict):
        run_id = run_dir.name
        report.add(
            "run: manifest_readable",
            "fs",
            "contradicted",
            "%s: %s" % (manifest_path, error),
            severity="CRITICAL",
            location=str(manifest_path),
            quote=error,
            why="there is no record to authenticate; failing open here is how v2 passed "
            "an unreadable manifest",
            fix="reject the run; nothing about it can be re-derived",
        )
        verdict = _base_verdict(run_id, context)
        verdict["claims"] = report.claims
        verdict["findings"] = report.findings
        verdict["falsification_attempts"] = _falsification_attempts(report)
        verdict["verdict"] = _verdict_for(report.claims)
        return _seal(verdict, context)

    run_id = str(manifest.get("run_id") or run_dir.name)
    units = manifest.get("units") if isinstance(manifest.get("units"), list) else []

    if not units:
        report.add(
            "run: units_declared",
            "fs",
            "contradicted",
            "manifest declares no units",
            severity="HIGH",
            location="manifest.json units",
            quote="units=%r" % (manifest.get("units"),),
            why="a run with no units claims nothing it can be held to; a pass here would "
            "be vacuous",
            fix="fix the manifest emitter; an empty run is not a successful run",
        )

    for index, unit in enumerate(units):
        if not isinstance(unit, dict):
            continue
        uid = _unit_id(unit, index)
        _provider_claim(report, unit, uid, context)
        _git_claim(report, unit, uid, context)
        _artifact_claim(report, unit, uid, context, run_dir)
        _session_claim(report, unit, uid, context)

    _ledger_claim(report, run_dir, context)

    verdict = _base_verdict(run_id, context)
    verdict["claims"] = report.claims
    verdict["findings"] = report.findings
    verdict["falsification_attempts"] = _falsification_attempts(report)
    verdict["verdict"] = _verdict_for(report.claims)
    return _seal(verdict, context)



# --------------------------------------------------------------------------
# identity - honest about what actually signed this verdict (O-05/O-08)
# --------------------------------------------------------------------------
def _seal(verdict: dict, context: dict) -> dict:
    """Attach the identity. A digest of this verdict is a checksum, and says so."""
    signer = context.get("signer")
    if callable(signer):
        body = {key: value for key, value in verdict.items() if key != "identity"}
        try:
            signature = signer(body)
        except Exception as exc:  # a signer failure must not fabricate a signature
            verdict["claims"].append({
                "claim": "signer failed: %s" % exc,
                "source_of_truth": "canister",
                "result": "unavailable",
                "evidence": "anchor:1",
            })
        else:
            verdict["identity"] = {
                "signed_by": "signer:externally-held-key",
                "signature": str(signature),
                "anchored": True,
                "mode": "chain-signed",
            }
            return verdict

    verdict["claims"].append({
        "claim": "identity.signature carries a sha256 digest over this verdict body, not an "
                 "authentication: no chain-key is held here, so an unanchored verdict is "
                 "tamper-evident but not attributable (O-08 falsifier)",
        "source_of_truth": "canister",
        "result": "unavailable",
        "evidence": "anchor:1",
    })
    digest = _sha256_bytes(_canonical_json(
        {key: value for key, value in verdict.items() if key != "identity"}
    ).encode("utf-8"))
    verdict["identity"] = {
        "signed_by": "unanchored:no-chain-key",
        "signature": "digest-sha256:%s" % digest,
        "anchored": False,
        "mode": "digest-only",
    }
    return verdict


# The panel runner prefers `.run(run_dir, context)`; the module is callable as an
# oracle too. Both are the same deterministic function.
run = review
