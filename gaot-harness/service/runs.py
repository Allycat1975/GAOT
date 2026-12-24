"""Read-only projections over a run directory.

Nothing here writes to the kernel tree. Every field returned is derived from the
artefacts the kernel itself produced (``manifest.json``, ``ledger.jsonl``, the log).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import ledger as ledger_mod
from .config import Settings
from .kernel import job_status as job_status_of

RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
UNIT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")

_SECRET_KEY_RE = re.compile(
    r"(?i)^(?:.*[_-])?(api[_-]?key|apikey|access[_-]?key|secret|token|password|passwd|authorization|credentials?)$"
)
# Raw provider traffic. A receipt carries the upstream endpoint and the request/response
# envelope, and provider_error carries whatever the provider said when it failed;
# neither is part of the run's evidence, and both have leaked before through the
# ledger-entry paths that skipped the summary redactor.
_PROVIDER_KEY_RE = re.compile(
    r"(?i)^(provider[_-]?(receipts?|error|request|response|payload|body)|raw[_-]?(response|request|body))$"
)
_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S
)
_INLINE_SECRET_RE = re.compile(r"(?im)\b(api[_ -]?key|token|password|secret)\s*[:=]\s*[^\s,;]+")

REDACTED = "[REDACTED]"


class RunNotFound(Exception):
    pass


def valid_run_id(value: str) -> bool:
    return bool(value) and RUN_ID_RE.match(value) is not None


def valid_unit_id(value: str) -> bool:
    return bool(value) and UNIT_ID_RE.match(value) is not None


def run_dir(settings: Settings, run_id: str) -> Path:
    if not valid_run_id(run_id):
        raise RunNotFound(run_id)
    path = settings.runs_dir / run_id
    if not path.is_dir():
        raise RunNotFound(run_id)
    return path


def redact(value: Any, *, provider_traffic: bool = False) -> Any:
    """Strip worker-prompt secrets and credential-shaped values from a projection.

    GET /v1/runs/{runId} must "never include worker prompts' secrets", so redaction
    is applied on the way out rather than trusted to the producer.

    ``provider_traffic`` additionally drops provider receipts/errors. That is for
    *ledger entries* only: an entry carries the provider's request/response envelope and
    the failure text, none of which belongs on the wire. The run projection keeps the
    receipts (and their usage counters) because that is the evidence view.
    """
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            name = str(key)
            if item not in (None, "", [], {}, 0):
                if provider_traffic and _PROVIDER_KEY_RE.match(name):
                    out[key] = REDACTED
                    continue
                if _SECRET_KEY_RE.search(name):
                    out[key] = REDACTED
                    continue
            out[key] = redact(item, provider_traffic=provider_traffic)
        return out
    if isinstance(value, list):
        return [redact(item, provider_traffic=provider_traffic) for item in value]
    if isinstance(value, str):
        text = _PRIVATE_KEY_RE.sub("[REDACTED PRIVATE KEY]", value)
        return _INLINE_SECRET_RE.sub(lambda m: f"{m.group(1)}={REDACTED}", text)
    return value


def redact_entries(entries: list) -> list:
    """Redact ledger entries for transport.

    Every path that serialises entries goes through this. The ledger endpoint returned
    raw entries while the run projection redacted them, so the same run leaked
    ``details.provider_receipts`` and ``details.provider_error`` through
    ``GET /v1/runs/{runId}/ledger`` and ``?include_ledger=true``.

    ``entry_hash`` is over the *unredacted* payload — that is why ``chainValid`` is
    reported alongside these entries rather than recomputed from them.
    """
    if not isinstance(entries, list):
        return []
    return [redact(entry, provider_traffic=True) for entry in entries]


def read_manifest_json(settings: Settings, run_id: str) -> dict | None:
    path = run_dir(settings, run_id) / "manifest.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def artefacts(settings: Settings, run_id: str) -> dict:
    path = run_dir(settings, run_id)
    files = []
    for child in sorted(path.iterdir(), key=lambda p: p.name.lower()):
        if child.is_file():
            files.append({"name": child.name, "bytes": child.stat().st_size})
    names = {item["name"] for item in files}
    # The 13-artefact contract is W3's; this is the subset a service reader can see.
    presence = {
        "manifest": "manifest.json" in names,
        "ledger": "ledger.jsonl" in names,
        "rationale": "rationale.log" in names,
        "prompts": sorted(n for n in names if n.endswith("_prompt.md")),
        "results": sorted(n for n in names if n.endswith("_result.md")),
        "evidence": sorted(n for n in names if n.endswith("_rlm_evidence.json")),
    }
    return {"files": files, "presence": presence}


def run_status(settings: Settings, run_id: str) -> tuple[str, dict | None]:
    """Return (status, job). Status is derived, never assumed.

    ``kernel.job_status`` reconciles "running" against the recorded pid, so a record
    left behind by a killed service reports ``crashed`` instead of claiming life
    forever — which is what made a dead run unresumable (409 run_in_progress).
    """
    job = job_status_of(settings, run_id)
    status = (job or {}).get("status")
    if status in {"running", "failed_to_start", "crashed"}:
        # The ledger outranks the supervisor record. `job_status` only knows that a pid is gone -
        # and the pid is also gone for every run recorded before the service started, after any
        # restart, and in the normal window between the child exiting and the supervisor writing
        # its exit. run/end is proof the run finished; a "running" or "crashed" record over it is
        # stale, not a verdict. Reporting `crashed` for a completed run made every API consumer
        # (and the UI) see a false status, and made the run look unresumable.
        if LedgerView(settings, run_id).has_run_end():
            return "finished", job
        if status == "running":
            return "running", job
        return status, job
    if not (settings.runs_dir / run_id / "ledger.jsonl").is_file():
        return ("starting" if job else "unknown"), job
    chain = LedgerView(settings, run_id)
    if chain.has_run_end():
        return "finished", job
    return "incomplete", job


class LedgerView:
    """Lazy ledger read for one run."""

    def __init__(self, settings: Settings, run_id: str):
        self.path = settings.runs_dir / run_id / "ledger.jsonl"
        self._report: dict | None = None

    @property
    def report(self) -> dict:
        if self._report is None:
            if not self.path.is_file():
                self._report = {
                    "chainValid": None,
                    "firstBreakSeq": None,
                    "firstBreakReason": "ledger.jsonl not found",
                    "seqContiguous": None,
                    "seqBreakSeq": None,
                    "entries": [],
                    "entryCount": 0,
                    "kinds": [],
                    "runEndPresent": False,
                    "runStartPresent": False,
                    "tornTail": False,
                    "parseErrorIndex": None,
                    "parseError": None,
                }
            else:
                self._report = ledger_mod.verify_ledger_file(self.path)
        return self._report

    def entries(self) -> list[dict]:
        return self.report["entries"]

    def has_run_end(self) -> bool:
        return bool(self.report["runEndPresent"])

    def start_payload(self) -> dict | None:
        for entry in self.entries():
            if entry.get("kind") == "run/start":
                return entry.get("payload") or {}
        return None


def project_run(settings: Settings, run_id: str, include_ledger: bool = False) -> dict:
    """GET /v1/runs/{runId}."""
    status, job = run_status(settings, run_id)
    manifest = read_manifest_json(settings, run_id)
    view = LedgerView(settings, run_id)
    start = view.start_payload() or {}
    payload = {
        "runId": run_id,
        "status": status,
        "dryRun": (manifest or {}).get("dry_run", (job or {}).get("dryRun")),
        "startedAt": (manifest or {}).get("started") or start.get("started_at"),
        "finishedAt": (manifest or {}).get("finished") or (job or {}).get("finishedAt"),
        "runDir": str(settings.runs_dir / run_id),
        "manifest": redact(manifest) if manifest else None,
        "manifestAvailable": manifest is not None,
        "ledger": {
            "entryCount": view.report["entryCount"],
            "kinds": view.report["kinds"],
            "chainValid": view.report["chainValid"],
            "runEndPresent": view.report["runEndPresent"],
        },
        "artefacts": artefacts(settings, run_id),
        "job": {
            "status": (job or {}).get("status"),
            "pid": (job or {}).get("pid"),
            "returnCode": (job or {}).get("returnCode"),
            "logPath": (job or {}).get("logPath"),
            "liveness": (job or {}).get("liveness"),
            "livenessReason": (job or {}).get("livenessReason"),
        },
    }
    if include_ledger:
        payload["ledger"]["entries"] = redact_entries(view.entries())
        payload["ledger"]["entriesRedacted"] = True
    return payload


def project_unit(settings: Settings, run_id: str, unit_id: str) -> dict | None:
    """GET /v1/runs/{runId}/units/{wu} — outcome, artifact, licence, budget, session."""
    unit: dict | None = None
    manifest = read_manifest_json(settings, run_id)
    for record in (manifest or {}).get("units", []):
        if record.get("work_unit") == unit_id:
            unit = dict(record)
            break

    view = LedgerView(settings, run_id)
    outcome_payload = None
    for entry in reversed(view.entries()):
        payload = entry.get("payload") or {}
        if entry.get("kind") == "unit/outcome" and payload.get("unit_id") == unit_id:
            outcome_payload = payload
            break

    if unit is None and outcome_payload is None:
        return None

    details = (outcome_payload or {}).get("details") or {}
    if unit is None:
        # Manifest not written yet (run still dispatching): shape the ledger view
        # into the same field names so a caller sees one contract.
        unit = {
            "work_unit": unit_id,
            "role": details.get("role"),
            "outcome": (outcome_payload or {}).get("outcome"),
            "artifact": details.get("artifact"),
            "artifact_hash": details.get("artifact_hash"),
            "licence_receipt": details.get("licence_receipt"),
            "budget_status": details.get("budget_status"),
            "timeout_receipt": details.get("timeout_receipt"),
            "session": details.get("session"),
            "source": "ledger",
        }

    return {
        "runId": run_id,
        "workUnitId": unit_id,
        "found": True,
        "outcome": unit.get("outcome"),
        "role": unit.get("role"),
        "avatar": unit.get("avatar"),
        "worker": unit.get("worker"),
        "boundary": unit.get("boundary"),
        "outputFile": unit.get("output_file"),
        "artifact": unit.get("artifact") or {},
        "artifactHash": unit.get("artifact_hash"),
        "licence": unit.get("licence_receipt") or {},
        "budget": {
            "status": unit.get("budget_status"),
            "timeoutStatus": unit.get("timeout_status"),
            "receipt": unit.get("timeout_receipt") or {},
            "costUsd": unit.get("cost_usd"),
        },
        "session": unit.get("session"),
        "packetId": unit.get("packet_id"),
        "selectedRlmVariables": unit.get("selected_rlm_variables") or [],
        "contextMode": unit.get("context_mode"),
        "providerReceipts": len(unit.get("provider_receipts") or []),
        "boundaryViolations": unit.get("boundary_violations"),
        "permissionDenials": unit.get("permission_denials"),
        "escalationStatus": unit.get("escalation_status"),
        "completionMissing": unit.get("completion_missing") or [],
        "record": redact(unit),
    }


def _resume_anchor_problem(settings: Settings, run_id: str, entries: list[dict]) -> str | None:
    """Mirror the kernel's anchor requirement: a resume needs an external local anchor.

    The kernel (ResumeIndex.assess -> anchor.verify_anchor) refuses an unanchored run
    with `anchor_absent`, and refuses an anchor whose seq/head do not equal the ledger.
    """
    anchor_path = settings.repo_root / "_anchors" / "ledger_anchors.jsonl"
    if not anchor_path.is_file():
        return "anchor_absent: no local anchor record exists for this run"
    records = []
    try:
        for raw in anchor_path.read_text(encoding="utf-8").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                record = json.loads(raw)
            except ValueError:
                continue
            if isinstance(record, dict) and record.get("run_id") == run_id:
                records.append(record)
    except OSError as exc:
        return f"anchor_unreadable: {exc}"
    if not records:
        return "anchor_absent: no local anchor record exists for this run"
    record = records[-1]
    expected_seq = len(entries)
    expected_head = entries[-1].get("entry_hash") if entries else None
    if record.get("seq") != expected_seq:
        return f"anchor_mismatch: anchored seq {record.get('seq')} does not equal ledger seq {expected_seq}"
    if record.get("head_hash") != expected_head:
        return "anchor_mismatch: anchored head hash does not equal the ledger head hash"
    return None


def resume_eligibility(settings: Settings, run_id: str, manifest_override: dict | None = None) -> dict:
    """Mirror ResumeIndex.verify_resumable without importing the kernel.

    Refusal reasons are returned, never softened: a resume onto changed work runs the
    wrong work and reports success.
    """
    view = LedgerView(settings, run_id)
    report = view.report
    if not report["entries"]:
        return {"eligible": False, "reason": "no ledger for this run"}
    if not report["chainValid"]:
        return {"eligible": False, "reason": f"ledger chain is invalid (first break seq {report['firstBreakSeq']})"}
    start = view.start_payload()
    if start is None:
        return {"eligible": False, "reason": "run/start is missing from the ledger"}
    recorded = start.get("manifest_fingerprint")
    if not recorded:
        return {"eligible": False, "reason": "run/start carries no manifest_fingerprint"}
    if report["runEndPresent"]:
        return {"eligible": False, "reason": "this run already ended (run/end present)"}
    anchor_problem = _resume_anchor_problem(settings, run_id, report["entries"])
    if anchor_problem is not None:
        return {"eligible": False, "reason": anchor_problem}

    manifest, source = manifest_override, "body"
    if manifest is None:
        stored = settings.jobs_dir / run_id / "input_manifest.json"
        if not stored.is_file():
            return {
                "eligible": False,
                "reason": "no stored input manifest for this run and none supplied; the fingerprint cannot be checked",
            }
        try:
            manifest = json.loads(stored.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return {"eligible": False, "reason": f"stored input manifest unreadable: {exc}"}
        source = "stored"

    current = ledger_mod.canonical_fingerprint(manifest)
    if current != recorded:
        return {
            "eligible": False,
            "reason": "the manifest changed since the run started",
            "recordedFingerprint": recorded,
            "currentFingerprint": current,
            "manifestSource": source,
        }
    return {
        "eligible": True,
        "reason": "ledger chain valid, manifest fingerprint matches, run/end absent",
        "manifestFingerprint": recorded,
        "manifestSource": source,
        "manifest": manifest,
    }
