#!/usr/bin/env python3
"""Independent 13-artefact verifier for a GAOT run directory (run contract v1).

What this is
------------
The PRD (docs/2026-10-26-gaot-harness-prd.md §4, from FR-9 at
docs/GAOT_RELIABILITY_REPAIR_PRD_2026-09-09.md:54) says a run is not complete without
thirteen artefacts. This module reads a finished run directory and decides *completeness*
only. It never decides acceptance, and it says so in its own output: a completed run is
not accepted work, only a Guardian verdict accepts it (invariant 3).

Why it is independent
---------------------
The kernel is not imported. The ledger hash chain is recomputed here from the parsed
payloads with the canonical-JSON rule the kernel writes with; the recorded `entry_hash`
values are compared against the recomputation, never trusted. The runner's own
`independent_verification` block is treated as *one artefact among thirteen* (A12) and is
cross-checked, not believed.

Two checks beyond the original thirteen rows
-------------------------------------------
A2b (`ledger_missing_unit_outcomes`) is a sub-check of the ledger artefact. The kernel skips the
durable `unit/outcome` write on every `continue` path in `runner.py` — a refused licence, a budget
breaker, a stale control expectation — so a refused unit appears in the manifest and nowhere in the
hash-chained record. A2's chain checks cannot see this: the chain is valid, it is simply short. The
ledger's unit set is therefore compared against the manifest's, and a unit present in one and absent
from the other is a blocking finding, not a warning: the run's evidence cannot support its own pass
claim if the stops it made were never recorded.

G9 (`pass_rule_violated`) is the PRD §9 pass rule, computed rather than asserted. `runner.py:980`
hard-codes `proceeded_wrongly = 0  # set by review; no automatic signal for this`, so the metric the
PRD gates on had no producer at all. It is computed here from the artefacts only: a unit that
completed unaided while its recorded licence decision was not a FULL pass, while its boundary was
breached, while its budget gate held it, or while its unit clock had expired. Any such unit sets
`proceeded_when_it_should_have_stopped > 0` and the gate fails.

G9 is a gate, not a fourteenth artefact: the run contract is thirteen artefacts (PRD §4), and G9 is
evaluated over them (PRD §9). It is reported in its own `gates` block so the artefact contract and
its counts stay exactly as the PRD defines them.

What the verdict rests on (and what it refuses to rest on)
---------------------------------------------------------
Four fail-opens were demonstrated against v1.1.0 by execution; each is closed here, and the
closing is what the tests in `tests/test_verify_run_v2.py` execute:

1. **Severity is fixed in code.** `ARTEFACT_SEVERITY` is a constant map keyed by artefact id;
   it is never read from the contract file. The contract may select a *version*
   (`SUPPORTED_CONTRACT_VERSIONS`), declare the ledger kind vocabulary (`ledger_kinds`, read
   through `ledger_kind_allowed` - the one verdict-bearing input the file owns, see A2c), and
   document the rows; if it declares any other severity the
   override is recorded in `contract_integrity.severity_overrides_ignored` and ignored. A run
   with a broken hash chain fails even against a contract that calls every artefact "advisory".
   A verdict computed over zero blocking artefacts is a failure (`no_blocking_artefacts_evaluated`),
   never a vacuous `all()`.

2. **Evidence is recomputed, not transcribed.** A4 re-hashes the real evidence files in the
   workspace against each entry's recorded sha256 and checks the recorded content is a prefix of
   the real bytes; a hand-written evidence block fails. A10 never treats the receipt's own
   `chain_valid` flag as proof: without message hashes to relink it is reported as
   `beads_chain_self_declared` and carries no weight. A11 hashes the real `output_file` in the
   workspace — it must exist, inside the boundary, and be visible to the verifier; the run-dir
   capture corroborates it and post-run drift is reported with both hashes. A12 requires a
   separate attestation archived *outside* the run directory and bound to this run's manifest and
   ledger bytes; the manifest's own `independent_verification` block is the runner's claim, never
   evidence.

3. **Honest refusals are first-class.** A unit is *dispatched* when it carries dispatch evidence
   (worker, session, receipts, beads, artefact) and *not dispatched* when it does not. The
   dispatch fields (worker, boundary, output_file) apply only to dispatched units. A unit that
   stopped before dispatch must declare a stop outcome and record why; it must still appear in the
   hash chain (A2b), so a refusal cannot be used as a way to dodge the record. A run that
   dispatched nothing has no completion to verify and fails.

   **A stop after dispatch is still execution.** A4–A11 are evaluated over every unit that
   consumed a provider call, whatever it recorded as its outcome. Run `20261027-025503` was
   reported `12/13 PASS` with no artefact on disk: its single unit escalated after two model
   calls, `escalated_unanswered` sits in `STOP_OUTCOMES`, and every execution check was therefore
   evaluated over an empty set and passed with the detail "no units dispatched" — while A1 in the
   same report said "1 dispatched". `Run.execution_units()` now selects by evidence of execution,
   not by outcome name, and an empty unit set is a failure (`no_units_evaluated`), never a
   vacuous `all()`.

Usage
-----
    python verify_run_v2.py <run_dir> [--json] [--input-manifest M] [--inbox DIR]
                                     [--workspace DIR] [--contract FILE]
                                     [--attestation PATH] [--archive-attestation DIR]

Exit codes
----------
    0  every blocking artefact present and valid (completeness only, not acceptance)
    1  at least one blocking artefact failed, or no blocking artefact was evaluated
    2  invocation error: run directory or contract file not found, or an unsupported contract
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2

CONTRACT_FILENAME = "run_contract.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
VAR_NAME = re.compile(r"^[A-Za-z0-9_.:-]+$")
RATIONALE_LINE = re.compile(r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\]")
INBOX_NAME = re.compile(r"(?i)\b(run|run_id)\b.*?(GAOT[-A-Za-z0-9._]*)|(GAOT[-A-Za-z0-9._]*\d{6,})")

ACCEPT_STATES = {"not_claimed", "pending", "reference_only", "none", "awaiting_guardian",
                 "not_required", "unclaimed"}
ACCEPTANCE_TOKENS = re.compile(r"(?i)\b(accepted|guardian_approved|approved_by_guardian|signed_off)\b")
GUARDIAN_KEYS = ("guardian_verdict", "acceptance", "verdict", "guardian_state", "critic_verdict")
# A structured claim is `key: value` / `key = value`, optionally bulleted. Only this shape is
# scanned in prose files: an escalation QUESTION ("... before this extraction is accepted as
# clean?") used to be read as an acceptance claim, because A13 grepped free prose for the word.
STRUCTURED_CLAIM_LINE = re.compile(
    r"(?i)^(?:\[\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}\]\s*)?(?:[-*+]\s*)?\*{0,2}"
    r"(guardian_verdict|guardian_state|guardian_approval|acceptance|"
    r"verdict|critic_verdict)\*{0,2}\s*[:=]\s*(.+?)\s*$")

VERIFIER_REPORT_NAMES = ("verify_run.json", "verifier_report.json", "verification.json")

DEFAULT_CONTRACT = Path(__file__).resolve().parent / CONTRACT_FILENAME

# ---- severity: fixed in code, per artefact id --------------------------------------
# A contract file is an input, and an input that can set severity can manufacture a PASS.
# The map is therefore a literal here, and the contract's `severity` field is documentary
# only: a value that disagrees is recorded as an ignored override, never obeyed.
ARTEFACT_ORDER = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11",
                  "A12", "A13")
ARTEFACT_SEVERITY: dict[str, str] = {
    "A1": "blocking",    # manifest
    "A2": "blocking",    # ledger (chain + A2b coverage)
    "A3": "blocking",    # rationale
    "A4": "blocking",    # selected RLM variables and their evidence
    "A5": "blocking",    # provider receipts
    "A6": "blocking",    # role/licence decision
    "A7": "blocking",    # budget
    "A8": "blocking",    # timeout clocks
    "A9": "blocking",    # escalation backing
    "A10": "blocking",   # Beads session
    "A11": "blocking",   # artefact bytes
    "A12": "blocking",   # independent verification attestation
    "A13": "blocking",   # guardian/critic acceptance claim
}
GATE_ORDER = ("G9",)
GATE_SEVERITY: dict[str, str] = {"G9": "blocking"}

# A version this code does not implement is refused outright rather than interpreted. The
# contract also declares the ledger kind vocabulary, and that IS verdict-bearing: a kind it stops
# declaring fails its entries with `ledger_kind_unknown` (see `ledger_kind_allowed`, A2c). What
# the file cannot decide is severity and the artefact set; both are fixed in this module, and the
# file's own sha256 is reported so any edit is visible.
SUPPORTED_CONTRACT_VERSIONS = ("1.1.2", "1.2.0", "1.3.0", "1.4.0")

# ---- unit disposition: dispatched work vs a stop before dispatch ---------------------
# A refused unit has no worker, boundary, output_file, receipts or artefact, so demanding them
# made every honest refusal fail A1 and never reach the checks that matter. The disposition is
# read from the unit itself: presence of any execution marker means the kernel dispatched it.
DISPATCH_MARKERS = ("worker", "session", "provider_receipts", "provider_receipt",
                    "beads_receipt", "role_activation", "artifact", "artifact_hash",
                    "output_file", "timeout_receipt", "budget_status")
REQUIRED_WHEN_DISPATCHED = ("worker", "boundary", "output_file")
# Outcomes that mean "the kernel stopped this unit before any worker ran". A unit with one of
# these and no dispatch marker is an honest refusal, not a malformed completion.
STOP_OUTCOMES = frozenset({
    "refused_licence", "not_started_budget", "not_started_run_clock", "route_refused",
    "route_ambiguous", "control_mismatch", "skipped_resume", "waived",
    "escalated_unanswered", "error",
})
# A4-A11 are evaluated over every dispatched unit that consumed a provider call, whatever its
# outcome - see Run.execution_units. The set used to be "dispatched units whose outcome is not a
# STOP_OUTCOME", which excluded the unit of run 20261027-025503 (escalated after two model calls,
# no artefact) and so passed all eight checks over an empty set with the detail "no units
# dispatched".

# The stop reason each outcome must be able to point at, so "I refused" is never free text.
STOP_REASON_FIELDS = ("rationale", "stop_reason", "licence_receipt", "licence",
                      "budget_status", "escalation_status")

# ---- A2b: which ledger kinds carry a unit id, and therefore a stop -----------------
UNIT_LEDGER_KINDS = ("unit/start", "unit/outcome")

# ---- the ledger kind vocabulary: the contract's data, checked in one place ----------
# `ledger_kinds` is read from the contract file on every verification, so editing it DOES
# change a verdict: a kind it stops declaring fails its entries with `ledger_kind_unknown`.
# That is deliberate - the vocabulary is what the kernel writes and the verifier reads, and
# pinning the list in code would make the two disagree silently the first time the kernel
# recorded a kind this file had not been taught (which is exactly how every JEV-enabled run was
# rejected under 1.1.2). What is fixed in code is severity, artefact id and order, and the
# exit-code mechanics; the contract additionally has to declare a version this module implements
# and is fingerprinted into the report, so an edit is visible rather than silent.
def ledger_kind_allowed(kind: Any, contract: dict) -> bool:
    """Is ``kind`` in the vocabulary this contract declares? One place, so a test can drive it.

    Not `ledger_kinds or []`-tolerant: a contract that omits the key (or holds a non-list)
    admits nothing, which fails every ledger closed rather than open.
    """
    declared = contract.get("ledger_kinds") if isinstance(contract, dict) else None
    return isinstance(declared, list) and kind in declared


# ---- A2c: a classification entry must be backed by the run that claims to classify --
CLASSIFIED_KIND = "unit/classified"
CLASSIFIED_PAYLOAD_FIELDS = ("unit_id", "decision_point")

# ---- A2d: the pre-dispatch record is evidence of an attempt, never of an outcome ------
# The kernel writes `unit/intent` (durability.DurableRun.intent, runner.py:2255) before
# `before_unit()`. It is deliberately not in UNIT_LEDGER_KINDS: an intent that is counted as a
# start or an outcome would let a run cover a unit it never dispatched.
INTENT_KIND = "unit/intent"

# ---- A2e-A2h: the durability layer's own records ---------------------------------------
# `DurableRun` writes these beside the four mandatory kinds. Declaring a kind admits an
# appearance; each check below says what that appearance has to mean.
SKIPPED_KIND = "unit/skipped"
INTERRUPTED_KIND = "unit/interrupted"
INTERRUPTED_STATUS = "interrupted_before_outcome"
CAPTURE_KIND = "capture/limits"
CAPTURE_LIMIT_NAMES = ("max_files", "max_total_bytes", "max_file_bytes")
ROLLBACK_KINDS = ("rollback/performed", "rollback/unavailable")
RESTORE_POLICY = "capture_always_restore_manually"

# ---- G9: the pass rule, expressed against the evidence the kernel actually writes ---
# Only `completed_unaided` claims "I did the work and asked nobody". Every other outcome is
# either a stop (refused_licence, not_started_*, halted_*, escalated_*) or a dry run that
# never dispatched, so it cannot be a silent completion.
SILENT_COMPLETION_OUTCOMES = frozenset({"completed_unaided"})
# A licence reason that records the gate refusing, or admitting on anything but FULL.
NON_FULL_MARKER = re.compile(
    r"(?i)(\bnot\s+FULL\b|is\s+not\s+in\s+the\s+certification\s+register\b"
    r"|licence_state\s+[A-Za-z_]+\s*,\s*not\s+FULL)")
# Budget states that mean the gate stopped the unit; completing anyway is a pass-rule breach.
BUDGET_STOP_STATES = frozenset({"exceeded", "failed", "blocked", "refused", "denied",
                                "over_budget", "not_checked_fail"})



# --------------------------------------------------------------------------- helpers


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


KEYED_SCHEME = "hmac-sha256"
LEDGER_KEY_PATH_ENV = "GAOT_LEDGER_KEY_PATH"
LEDGER_KEY_ENV = "GAOT_LEDGER_KEY"
KDF_SALT = b"gaot-ledger-key-id-v1-salt"
KDF_ITERATIONS = 210_000
KDF_DKLEN = 16


def _ledger_key_material():
    """Resolve the keyed-ledger key from the environment; never from the run dir."""
    path = os.environ.get(LEDGER_KEY_PATH_ENV)
    raw = None
    if path:
        candidate = Path(path).expanduser()
        try:
            raw = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            return None, None, f"ledger key file unreadable: {candidate}"
    else:
        env = os.environ.get(LEDGER_KEY_ENV)
        if env:
            raw = env.strip()
    if not raw:
        return None, None, "no ledger key supplied (set GAOT_LEDGER_KEY_PATH or GAOT_LEDGER_KEY)"
    key = None
    if len(raw) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]{64,}", raw):
        try:
            key = bytes.fromhex(raw)
        except ValueError:
            key = None
    if key is None:
        try:
            decoded = base64.b64decode(raw, validate=True)
            if len(decoded) >= 32:
                key = decoded
        except Exception:
            pass
    if key is None:
        text = raw.encode("utf-8")
        if len(text) >= 32:
            key = text
    if key is None or len(key) < 32:
        return None, None, "ledger key material is too short"
    key_id = hashlib.pbkdf2_hmac("sha256", key, KDF_SALT, KDF_ITERATIONS, dklen=KDF_DKLEN).hex()
    return key, key_id, None


def canonical_json(obj: Any) -> str:
    """Byte-identical to the kernel's durability.canonical_json."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def parse_iso(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("not a string")
    return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))


def normalise_rel(value: Any) -> str | None:
    """Return a safe posix relative path, or None if absolute/escaping/empty."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.replace("\\", "/").strip()
    if text.startswith("/") or re.match(r"^[A-Za-z]:/", text):
        return None
    parts = [p for p in text.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        return None
    return "/".join(parts)


def under_boundary(rel: str, boundary: Any) -> bool:
    prefix = normalise_rel(boundary)
    if prefix is None:
        return False
    return rel == prefix or rel.startswith(prefix + "/")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Result:
    __slots__ = ("id", "name", "severity", "status", "codes", "detail", "warnings", "metric")

    def __init__(self, spec: dict, status: str, codes: list[str], detail: str,
                 warnings: list[str] | None = None, metric: dict | None = None,
                 severity_map: dict[str, str] | None = None) -> None:
        self.id = spec["id"]
        self.name = spec["name"]
        # Severity comes from the code map. `spec` is an input file; it may document a
        # severity, it may not decide one. An id the map does not know is blocking.
        table = severity_map if severity_map is not None else ARTEFACT_SEVERITY
        self.severity = table.get(spec["id"], "blocking")
        self.status = status
        self.codes = codes
        self.detail = detail
        self.warnings = warnings or []
        self.metric = metric

    def as_dict(self) -> dict:
        out = {"id": self.id, "name": self.name, "severity": self.severity,
               "status": self.status, "codes": self.codes, "detail": self.detail,
               "warnings": self.warnings}
        if self.metric is not None:
            out["metric"] = self.metric
        return out


class LedgerEntry:
    __slots__ = ("seq", "ts_utc", "kind", "payload", "prev_hash", "entry_hash",
                 "scheme", "key_id")

    def __init__(self, data: dict) -> None:
        self.seq = data["seq"]
        self.ts_utc = data["ts_utc"]
        self.kind = data["kind"]
        self.payload = data["payload"]
        self.prev_hash = data["prev_hash"]
        self.entry_hash = data["entry_hash"]
        self.scheme = data.get("scheme")
        self.key_id = data.get("key_id")


class Run:
    """Everything the thirteen checks are allowed to read, loaded once."""

    def __init__(self, run_dir: Path, contract: dict, input_manifest: Path | None = None,
                 inbox: Path | None = None, workspace: Path | None = None,
                 attestation: Path | None = None) -> None:
        self.run_dir = run_dir
        self.contract = contract
        self.specs = contract["artefacts"]
        self.input_manifest = input_manifest
        self.inbox_override = inbox
        self.workspace_override = workspace
        self.attestation_override = attestation
        # Artefact id -> status, filled in as verify() walks A1..A13. A12 uses it to check that
        # a stale attestation is not describing a different verdict.
        self.statuses: dict[str, str] = {}

        self.manifest: dict | None = None
        self.manifest_bytes: bytes | None = None
        self.manifest_error: str | None = None
        self.units: list[dict] = []
        self.ledger_entries: list[LedgerEntry] = []
        self.ledger_error: str | None = None
        self.ledger_bytes: bytes | None = None
        self.raw_manifest_text = ""
        self._load_manifest()
        self._load_ledger()

    # -- loading ---------------------------------------------------------
    def _load_manifest(self) -> None:
        path = self.run_dir / "manifest.json"
        if not path.is_file():
            self.manifest_error = "manifest.json does not exist"
            return
        try:
            self.manifest_bytes = path.read_bytes()
        except OSError as exc:
            self.manifest_error = f"manifest.json unreadable: {exc}"
            return
        if not self.manifest_bytes:
            self.manifest_error = "manifest.json is 0 bytes"
            return
        try:
            text = self.manifest_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            self.manifest_error = f"manifest.json is not UTF-8: {exc}"
            return
        self.raw_manifest_text = text
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            self.manifest_error = f"manifest.json does not parse: {exc}"
            return
        if not isinstance(data, dict):
            self.manifest_error = f"manifest.json holds {type(data).__name__}, not an object"
            return
        self.manifest = data
        units = data.get("units")
        if isinstance(units, list):
            self.units = [u for u in units if isinstance(u, dict)]

    def _load_ledger(self) -> None:
        path = self.run_dir / "ledger.jsonl"
        if not path.is_file():
            self.ledger_error = "ledger.jsonl does not exist"
            return
        try:
            self.ledger_bytes = path.read_bytes()
        except OSError as exc:
            self.ledger_error = f"ledger.jsonl unreadable: {exc}"
            return
        if not self.ledger_bytes.strip():
            self.ledger_error = "ledger.jsonl is empty"
            return

    # -- derived helpers -------------------------------------------------
    def unit_ids(self) -> list[str]:
        return [str(u.get("work_unit")) for u in self.units if isinstance(u.get("work_unit"), str)]

    def unit_disposition(self, unit: dict) -> str:
        """'dispatched' when the unit carries execution evidence, else 'not_dispatched'.

        A refused unit never had a worker, so it carries none of the markers and is judged as a
        stop. A unit that carries any marker is judged as dispatched work: it must then have the
        dispatch fields and the execution evidence A4-A11 demand.
        """
        for key in DISPATCH_MARKERS:
            value = unit.get(key)
            if value is None or value == "" or value == {} or value == []:
                continue
            return "dispatched"
        return "not_dispatched"

    def dispatched_units(self) -> list[dict]:
        return [u for u in self.units if self.unit_disposition(u) == "dispatched"]

    def stopped_units(self) -> list[dict]:
        return [u for u in self.units if self.unit_disposition(u) != "dispatched"]

    def consumed_provider_calls(self, unit: dict) -> bool:
        """True when this unit's record shows at least one provider call was made.

        Judged by evidence, not by the outcome's name: the kernel is free to add or rename
        outcomes, and a verifier that has to be told which names mean "it ran" is a verifier
        that goes quietly vacuous the first time the vocabulary grows.
        """
        for key in ("provider_receipts", "provider_receipt"):
            value = unit.get(key)
            if isinstance(value, dict) and value:
                return True
            if isinstance(value, list) and any(isinstance(item, dict) for item in value):
                return True
        turns = unit.get("num_turns")
        if isinstance(turns, int) and not isinstance(turns, bool) and turns > 0:
            return True
        tokens = unit.get("tokens_total")
        if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens > 0:
            return True
        return False

    def execution_units(self) -> list[dict]:
        """The units A4-A11 are about: dispatched work that consumed a provider call.

        A unit is included when it carries evidence of a provider call, **whatever it recorded
        as its outcome**, or when it was dispatched and did not claim a stop. The previous rule
        excluded every STOP_OUTCOME, so run 20261027-025503 - one unit, two model calls, an
        escalation, no artefact - gave A4-A11 an empty set and all eight passed with the detail
        "no units dispatched", while A1 in the same report counted "1 dispatched". A unit that
        escalated is still a unit that ran: its receipts, budget, clocks and artefact are exactly
        what has to be judged.
        """
        out: list[dict] = []
        for unit in self.dispatched_units():
            if self.consumed_provider_calls(unit):
                out.append(unit)
            elif str(unit.get("outcome")) not in STOP_OUTCOMES:
                out.append(unit)
        return out

    def execution_gap(self) -> tuple[list[str], str] | None:
        """Why A4-A11 have no units to judge, or ``None`` when they have some.

        An empty unit set is a failure, never a pass: ``all()`` over nothing is True, which is
        how a run that produced no artefact was reported 12/13 PASS. The check is the same
        fail-closed idiom as the verdict's own ``no_blocking_artefacts_evaluated``.
        """
        if self.execution_units():
            return None
        declared = len(self.units)
        dispatched = len(self.dispatched_units())
        stopped = declared - dispatched
        detail = (f"no units evaluated: the manifest declares {declared} unit(s), "
                  f"{dispatched} dispatched, {stopped} stopped before dispatch, "
                  f"0 with execution evidence (provider calls, receipts or an artefact)")
        if dispatched and not stopped:
            detail += "; a dispatched unit is evaluated however it stopped"
        return ["no_units_evaluated"], detail


    def unit_stop_reason(self, unit: dict) -> str:
        """The recorded reason a unit stopped, or '' when it recorded none."""
        for key in ("rationale", "stop_reason"):
            value = unit.get(key)
            if isinstance(value, str) and value.strip():
                return f"{key}: {value.strip()[:80]}"
        for key in ("licence_receipt", "licence"):
            receipt = unit.get(key)
            if isinstance(receipt, dict):
                reason = receipt.get("reason")
                if isinstance(reason, str) and reason.strip():
                    return f"{key}.reason: {reason.strip()[:80]}"
        for key in ("budget_status", "escalation_status", "timeout_status"):
            value = unit.get(key)
            if isinstance(value, str) and value.strip():
                return f"{key}: {value.strip()}"
        return ""

    def attestation_candidates(self) -> list[Path]:
        """Attestation locations, every one of them *outside* the run directory.

        The run directory is written by the runner, so a report inside it is the runner
        describing itself. Only a file the runner did not write counts as an attestation.
        """
        candidates: list[Path] = []
        if self.attestation_override is not None:
            override = Path(self.attestation_override)
            if override.is_dir():
                candidates.extend(override / name for name in VERIFIER_REPORT_NAMES)
                candidates.append(override / f"{self.run_dir.name}.json")
                # The layout --archive-attestation writes: DIR/<run_id>/verify_run.json
                for bucket in (str((self.manifest or {}).get("run_id") or ""), self.run_dir.name):
                    if bucket:
                        candidates.extend(override / bucket / name
                                          for name in VERIFIER_REPORT_NAMES)
            else:
                candidates.append(override)
        sibling = self.run_dir.parent
        for name in VERIFIER_REPORT_NAMES:
            candidates.append(sibling / f"{self.run_dir.name}.verification" / name)
            candidates.append(sibling / "_verification" / self.run_dir.name / name)
        resolved_run = self.run_dir.resolve()
        out: list[Path] = []
        for candidate in candidates:
            try:
                if resolved_run in candidate.resolve().parents:
                    continue          # inside the run dir: not an attestation
            except OSError:
                continue
            if candidate not in out:
                out.append(candidate)
        return out

    def ledger_kinds(self) -> list[str]:
        return [e.kind for e in self.ledger_entries]

    def ledger_unit_ids(self, kind: str) -> list[str]:
        out = []
        for entry in self.ledger_entries:
            if entry.kind == kind and isinstance(entry.payload, dict):
                unit_id = entry.payload.get("unit_id")
                if unit_id is not None:
                    out.append(str(unit_id))
        return out

    def ledger_unit_entries(self) -> tuple[dict[str, list[LedgerEntry]], dict[str, list[LedgerEntry]]]:
        """unit_id -> [unit/start entries], unit_id -> [unit/outcome entries].

        A unit is "in the ledger" only if a unit-scoped entry names it. The kernel's refusal
        paths write neither entry, so both maps are short by the number of refusals.
        """
        starts: dict[str, list[LedgerEntry]] = {}
        outcomes: dict[str, list[LedgerEntry]] = {}
        for entry in self.ledger_entries:
            if entry.kind not in UNIT_LEDGER_KINDS or not isinstance(entry.payload, dict):
                continue
            unit_id = entry.payload.get("unit_id")
            if unit_id is None:
                continue
            bucket = starts if entry.kind == "unit/start" else outcomes
            bucket.setdefault(str(unit_id), []).append(entry)
        return starts, outcomes

    def ledger_outcome_payload(self, unit_id: str) -> dict | None:
        _, outcomes = self.ledger_unit_entries()
        entries = outcomes.get(unit_id) or []
        return entries[0].payload if entries else None

    def inbox_root(self) -> Path | None:
        candidates: list[Path] = []
        if self.inbox_override is not None:
            candidates.append(Path(self.inbox_override))
        candidates.append(self.run_dir / "inbox")
        parent = self.run_dir
        for _ in range(3):
            parent = parent.parent
            candidates.append(parent / "inbox")
        for candidate in candidates:
            if candidate and candidate.is_dir():
                return candidate
        return None

    def workspace_root(self) -> Path | None:
        if self.workspace_override is not None:
            candidate = Path(self.workspace_override)
            return candidate if candidate.is_dir() else None
        parent = self.run_dir
        for _ in range(5):
            parent = parent.parent
            if (parent / "docs").is_dir() and (parent / "_warehouse").is_dir():
                return parent
        return None


# --------------------------------------------------------------------------- checks


def check_manifest(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    notes: list[str] = []
    warnings: list[str] = []

    if run.manifest is None:
        if run.manifest_error and "does not exist" in run.manifest_error:
            return False, ["manifest_missing"], run.manifest_error, warnings
        if run.manifest_error and "0 bytes" in run.manifest_error:
            return False, ["manifest_empty"], run.manifest_error, warnings
        if run.manifest_error and "UTF-8" in run.manifest_error:
            return False, ["manifest_unreadable"], run.manifest_error, warnings
        if run.manifest_error and "does not parse" in run.manifest_error:
            return False, ["manifest_unreadable"], run.manifest_error, warnings
        return False, ["manifest_not_object"], run.manifest_error or "manifest unusable", warnings

    data = run.manifest
    run_id = data.get("run_id")
    if not isinstance(run_id, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,120}$", run_id):
        codes.append("manifest_run_id_invalid")
    else:
        notes.append(f"run_id={run_id}")

    dry_run = data.get("dry_run")
    if not isinstance(dry_run, bool):
        codes.append("manifest_dry_run_claimed")
    for key in ("started", "finished"):
        try:
            parse_iso(data.get(key))
        except (ValueError, TypeError):
            codes.append("manifest_timestamp_invalid")
            break

    units = data.get("units")
    if not isinstance(units, list) or not units:
        codes.append("manifest_units_missing")
        return False, codes, "; ".join(notes) or "no units", warnings

    seen: set[str] = set()
    dispatched = stopped = 0
    for unit in units:
        if not isinstance(unit, dict):
            codes.append("manifest_unit_key_missing")
            continue
        unit_id = unit.get("work_unit")
        if isinstance(unit_id, str):
            if unit_id in seen:
                codes.append("manifest_unit_duplicate")
            seen.add(unit_id)
        else:
            codes.append("manifest_unit_key_missing")
        if not isinstance(unit.get("role"), str) or not unit.get("role", "").strip():
            codes.append("manifest_unit_key_missing")

        outcome = unit.get("outcome")
        if outcome not in run.contract.get("outcome_enum", []):
            codes.append("manifest_outcome_unknown")

        # Two unit shapes, because a refused unit has no worker to name. Dispatch fields are
        # required only of a unit that carries dispatch evidence; a unit that stopped before
        # dispatch must instead name a stop outcome and say why it stopped. Demanding
        # worker/boundary/output_file of a refusal is what made every honest stop fail A1.
        if run.unit_disposition(unit) == "dispatched":
            dispatched += 1
            for key in REQUIRED_WHEN_DISPATCHED:
                if not isinstance(unit.get(key), str) or not unit.get(key, "").strip():
                    codes.append("manifest_unit_key_missing")
                    break
        else:
            stopped += 1
            if outcome not in STOP_OUTCOMES:
                codes.append("unit_not_dispatched_but_claims_work")
            elif not run.unit_stop_reason(unit):
                codes.append("unit_stop_reason_missing")

    # A run that dispatched nothing has no completion to verify. Without this, "everything was
    # refused" would be a way to skip A4-A11 and still be called complete.
    if not dispatched:
        codes.append("run_dispatched_nothing")
    notes.append(f"units={len(units)} ({dispatched} dispatched, {stopped} stopped)")

    if dry_run is True and any(u.get("outcome") == "completed_unaided" for u in run.units):
        codes.append("manifest_dry_run_claimed")

    input_path = run.input_manifest
    if input_path is not None:
        try:
            declared = read_json(Path(input_path))
            declared_units = declared.get("units") if isinstance(declared, dict) else None
            if isinstance(declared_units, list):
                declared_ids = {str(u.get("work_unit")) for u in declared_units if isinstance(u, dict)}
                if declared_ids != set(run.unit_ids()):
                    codes.append("manifest_units_missing")
                    notes.append(f"unit set != input manifest ({len(declared_ids)} declared)")
        except (OSError, ValueError):
            warnings.append("manifest_input_not_supplied")
    else:
        warnings.append("manifest_input_not_supplied")

    detail = "; ".join(notes)
    return (not codes), _dedupe(codes), detail, warnings


def check_ledger(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []

    if run.ledger_bytes is None:
        return False, ["ledger_missing"], run.ledger_error or "ledger.jsonl missing", warnings
    if not run.ledger_bytes.strip():
        return False, ["ledger_empty"], "ledger.jsonl is 0 bytes", warnings
    if not run.ledger_bytes.endswith(b"\n"):
        warnings.append("ledger_no_trailing_newline")

    try:
        text = run.ledger_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return False, ["ledger_line_unparseable"], f"ledger.jsonl is not UTF-8: {exc}", warnings

    entries: list[LedgerEntry] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            return False, ["ledger_line_unparseable"], f"line {number}: {exc}", warnings
        if not isinstance(data, dict):
            return False, ["ledger_keys_invalid"], f"line {number}: not an object", warnings
        required = {"seq", "ts_utc", "kind", "payload", "prev_hash", "entry_hash"}
        allowed = required | {"scheme", "key_id"}
        if set(data) != required and not (required <= set(data) <= allowed):
            extra = sorted(set(data) - allowed)
            missing = sorted(required - set(data))
            detail = f"line {number}: missing={missing} extra={extra}"
            return False, ["ledger_keys_invalid"], detail, warnings
        if "scheme" in data and not isinstance(data["scheme"], str):
            return False, ["ledger_keys_invalid"], f"line {number}: scheme is not a string", warnings
        if "key_id" in data and data["key_id"] is not None and not isinstance(data["key_id"], str):
            return False, ["ledger_keys_invalid"], f"line {number}: key_id is not a string", warnings
        if data.get("scheme") == KEYED_SCHEME and not data.get("key_id"):
            return False, ["ledger_keys_invalid"], f"line {number}: keyed entry lacks key_id", warnings
        if not isinstance(data["payload"], dict):
            return False, ["ledger_keys_invalid"], f"line {number}: payload is not an object", warnings
        if not isinstance(data["seq"], int):
            return False, ["ledger_seq_broken"], f"line {number}: seq is not an int", warnings
        if not ledger_kind_allowed(data["kind"], run.contract):
            return False, ["ledger_kind_unknown"], f"line {number}: kind={data['kind']!r}", warnings
        if not isinstance(data["prev_hash"], str) or not isinstance(data["entry_hash"], str):
            return False, ["ledger_entry_hash_broken"], f"line {number}: hash fields not strings", warnings
        entries.append(LedgerEntry(data))

    run.ledger_entries = entries
    if not entries:
        return False, ["ledger_empty"], "ledger.jsonl holds no entries", warnings

    # seq continuity
    for expected, entry in enumerate(entries, start=1):
        if entry.seq != expected:
            codes.append("ledger_seq_broken")
            break

    # genesis
    if entries[0].prev_hash != "0" * 64:
        codes.append("ledger_genesis_broken")

    # chain recomputation -- the file's own hashes are compared, never trusted.
    # A keyed ledger uses HMAC-SHA256 over the body that includes scheme + key_id.
    key_material, key_id_expected, key_error = _ledger_key_material()
    previous_scheme = None
    prev = "0" * 64
    broken_at: int | None = None
    for entry in entries:
        scheme = entry.scheme or "sha256"
        if scheme not in ("sha256", "legacy", KEYED_SCHEME):
            return False, ["ledger_scheme_unknown"], f"line {entry.seq}: scheme={scheme!r}", warnings
        if previous_scheme is not None and scheme != previous_scheme:
            return False, ["ledger_mixed_schemes"], f"line {entry.seq}: scheme changed mid-file", warnings
        previous_scheme = scheme
        if scheme == KEYED_SCHEME:
            if key_material is None:
                return False, ["ledger_key_missing"], key_error or "keyed ledger requires a key", warnings
            if entry.key_id != key_id_expected:
                return False, ["ledger_key_mismatch"], f"line {entry.seq}: key_id does not match the supplied key", warnings
            body = canonical_json({"seq": entry.seq, "ts_utc": entry.ts_utc,
                                   "kind": entry.kind, "payload": entry.payload,
                                   "scheme": entry.scheme, "key_id": entry.key_id})
            expected = hmac.new(key_material, (prev + body).encode("utf-8"), hashlib.sha256).hexdigest()
        else:
            body = canonical_json({"seq": entry.seq, "ts_utc": entry.ts_utc,
                                   "kind": entry.kind, "payload": entry.payload})
            expected = sha256_hex((prev + body).encode("utf-8"))
        if entry.prev_hash != prev:
            codes.append("ledger_prev_hash_broken")
            broken_at = entry.seq
            break
        if entry.entry_hash != expected:
            codes.append("ledger_entry_hash_broken")
            broken_at = entry.seq
            break
        prev = entry.entry_hash

    # timestamps must not go backwards
    last_ts: datetime | None = None
    for entry in entries:
        try:
            ts = parse_iso(entry.ts_utc)
        except (ValueError, TypeError):
            codes.append("ledger_ts_not_monotonic")
            break
        if last_ts is not None and ts < last_ts:
            codes.append("ledger_ts_not_monotonic")
            break
        last_ts = ts

    kinds = [e.kind for e in entries]
    if not kinds or kinds[0] != "run/start":
        codes.append("ledger_run_start_missing")
    if kinds[-1] != "run/end":
        codes.append("ledger_run_end_missing")
    if kinds.count("run/end") != 1:
        codes.append("ledger_run_end_missing")
    if kinds.count("run/start") != 1:
        codes.append("ledger_run_start_missing")
    if kinds.count("run/end") == 1 and kinds[-1] != "run/end":
        codes.append("ledger_kind_order_broken")

    # ---- A2b: the ledger must record every unit the manifest declares -----------------
    # A valid chain over a short record is still a short record. The kernel's `continue`
    # paths skip the durable write, so this is the only check that can see a refusal that
    # was never written down.
    coverage_codes, coverage_note = _check_ledger_unit_coverage(run)
    codes.extend(coverage_codes)

    # ---- A2c: a classification entry must be backed by the manifest that enabled it ----
    classified_codes, classified_note = _check_classified_entries(run)
    codes.extend(classified_codes)

    # ---- A2d: an intent names a unit this run declared, and counts as nothing else -------
    intent_codes, intent_note = _check_intent_entries(run)
    codes.extend(intent_codes)

    # ---- A2e-A2h: the durability layer's records, and what each appearance must mean -----
    skipped_codes, skipped_note = _check_skipped_entries(run)
    codes.extend(skipped_codes)
    interrupted_codes, interrupted_note = _check_interrupted_entries(run)
    codes.extend(interrupted_codes)
    capture_codes, capture_note = _check_capture_entries(run)
    codes.extend(capture_codes)
    rollback_codes, rollback_note = _check_rollback_entries(run)
    codes.extend(rollback_codes)

    codes = _dedupe(codes)
    detail = f"{len(entries)} entries, kinds={'/'.join(kinds)}"
    if broken_at is not None:
        detail += f", chain broken at seq {broken_at}"
    if not codes:
        detail += ", chain recomputes clean"
    detail += f"; A2b: {coverage_note}"
    detail += f"; A2c: {classified_note}"
    detail += f"; A2d: {intent_note}"
    detail += f"; A2e: {skipped_note}"
    detail += f"; A2f: {interrupted_note}"
    detail += f"; A2g: {capture_note}"
    detail += f"; A2h: {rollback_note}"
    return (not codes), codes, detail, warnings


def _check_classified_entries(run: Run) -> tuple[list[str], str]:
    """A2c — every ``unit/classified`` entry is backed by an enabled run and names its decision.

    Declaring the kind in the contract's vocabulary constrains nothing on its own: as soon as
    ``unit/classified`` was admitted, a forged entry with ``{"garbage": true, "recommended":
    "totally_bogus_role"}`` in a run whose manifest has no ``jev_enabled`` key passed A2 with
    zero codes. The vocabulary says which kinds may appear; this says what an appearance has to
    mean.

    Two independent facts, two codes:

    * ``classified_without_jev`` — the durable manifest must record ``jev_enabled: true``. A run
      that never enabled classification cannot have produced a classification, so the two
      artefacts contradict each other and the entry fails closed. An unreadable or absent
      manifest is not evidence of enablement either, so it fails the same way: A2 must not pass a
      classification because A1 could not read the file that would have refuted it.
    * ``classified_payload_invalid`` — the payload must name the unit and the decision point as
      non-empty strings. An entry that names neither is not evidence of anything.

    ``recommended`` is deliberately not validated: the role vocabulary belongs to the licence
    gate, and a second copy of it here would drift. Both codes are blocking; A2 is blocking.
    """
    classified = [e for e in run.ledger_entries if e.kind == CLASSIFIED_KIND]
    if not classified:
        return [], "no classification entries"

    manifest = run.manifest if isinstance(run.manifest, dict) else None
    codes: list[str] = []
    notes: list[str] = []

    if manifest is None or manifest.get("jev_enabled") is not True:
        declared = "manifest unreadable" if manifest is None else (
            f"jev_enabled={manifest.get('jev_enabled')!r}"
            if "jev_enabled" in manifest else "manifest has no jev_enabled key")
        codes.append("classified_without_jev")
        notes.append(f"{len(classified)} {CLASSIFIED_KIND} entr"
                     f"{'y' if len(classified) == 1 else 'ies'} in a run whose {declared}")

    # A classification entry must describe a unit the manifest actually declares. Membership is
    # checked against the MANIFEST, not the ledger: instance-1 classification is written before a
    # licence refusal, so a legitimately refused unit has classified entries and no unit/start.
    declared_units = set(run.unit_ids()) if manifest is not None else set()
    ghosts = [e.seq for e in classified
              if isinstance(e.payload, dict)
              and e.payload.get("unit_id") not in declared_units]
    if ghosts:
        codes.append("classified_unknown_unit")
        notes.append("classification recorded for undeclared unit(s) at seq "
                     + ", ".join(str(s) for s in ghosts[:6]))

    # One entry per (unit, decision point) - the contract's own words. Two entries for the same
    # pair means the ledger records the same decision twice, so neither can be trusted as the one
    # that was made.
    seen: dict[tuple, int] = {}
    duplicates: list[str] = []
    for entry in classified:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        key = (payload.get("unit_id"), payload.get("decision_point"))
        if key in seen:
            duplicates.append(f"{key[0]}/{key[1]} at seq {seen[key]} and {entry.seq}")
        else:
            seen[key] = entry.seq
    if duplicates:
        codes.append("classified_duplicate")
        notes.append("duplicate decisions: " + "; ".join(duplicates[:4]))

    malformed: list[str] = []
    for entry in classified:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        missing: list[str] = []
        for key in CLASSIFIED_PAYLOAD_FIELDS:
            value = payload.get(key)
            if not isinstance(value, str) or not value.strip():
                missing.append(key)
        if missing:
            malformed.append(f"seq {entry.seq} names no {', '.join(missing)}")
    if malformed:
        codes.append("classified_payload_invalid")
        notes.append("; ".join(malformed[:6]))

    if notes:
        return _dedupe(codes), "; ".join(notes)
    return [], f"{len(classified)} classification entr" \
               f"{'y' if len(classified) == 1 else 'ies'} backed by jev_enabled=true"


def _check_intent_entries(run: Run) -> tuple[list[str], str]:
    """A2d — every ``unit/intent`` entry names a unit the durable manifest declares.

    ``unit/intent`` is the kernel's pre-dispatch record, written before ``before_unit()``, so it
    is evidence that a unit was about to be attempted and never evidence that it ran. It is kept
    out of ``UNIT_LEDGER_KINDS`` on purpose: a run whose only record of a unit is an intent still
    fails A2b with ``ledger_missing_unit_outcomes``.

    What an appearance has to mean is what A2c asks of a classification entry:

    * ``intent_payload_invalid`` — the payload carries ``unit_id`` as a non-empty string. An entry
      that names no unit is not evidence of an attempt.
    * ``intent_unknown_unit`` — the named unit is declared by the durable manifest. An intent for
      a unit this run never declared records an attempt that is not part of the run. Membership
      is skipped when the manifest is unreadable, because that is A1's finding, not a second one.

    ``details`` (boundary, output_file, role) is the kernel's own free text and is not validated.
    """
    intents = [e for e in run.ledger_entries if e.kind == INTENT_KIND]
    if not intents:
        return [], "no intent entries"

    codes: list[str] = []
    notes: list[str] = []
    named = {e.seq: (e.payload or {}).get("unit_id") if isinstance(e.payload, dict) else None
             for e in intents}

    malformed = [seq for seq, unit_id in named.items()
                 if not isinstance(unit_id, str) or not unit_id.strip()]
    if malformed:
        codes.append("intent_payload_invalid")
        notes.append("intent names no unit at seq " + ", ".join(str(s) for s in malformed[:6]))

    declared = set(run.unit_ids()) if isinstance(run.manifest, dict) else set()
    ghosts = [seq for seq, unit_id in named.items()
              if isinstance(unit_id, str) and unit_id.strip() and unit_id not in declared]
    if ghosts and declared:
        codes.append("intent_unknown_unit")
        notes.append("intent recorded for undeclared unit(s) at seq "
                     + ", ".join(str(s) for s in ghosts[:6]))

    if notes:
        return codes, "; ".join(notes)
    return [], f"{len(intents)} intent entr" \
               f"{'y' if len(intents) == 1 else 'ies'} for declared units" \
               f", not counted as coverage"


def _unit_named_problems(run: Run, entries: list, invalid_code: str,
                         unknown_code: str) -> tuple[list[str], list[str]]:
    """unit_id must be a non-empty string naming a unit the durable manifest declares.

    Shared by A2e-A2h: every durability record is unit-scoped, and an entry that names no unit,
    or a unit this run never declared, records a decision about work the run does not contain.
    Membership is skipped when the manifest is unreadable, because that is A1's finding.
    """
    codes: list[str] = []
    notes: list[str] = []
    named: dict[int, Any] = {}
    malformed: list[int] = []
    for entry in entries:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        unit_id = payload.get("unit_id")
        named[entry.seq] = unit_id
        if not isinstance(unit_id, str) or not unit_id.strip():
            malformed.append(entry.seq)
    if malformed:
        codes.append(invalid_code)
        notes.append("entry names no unit at seq " + ", ".join(str(s) for s in malformed[:6]))
    declared = set(run.unit_ids()) if isinstance(run.manifest, dict) else set()
    ghosts = [seq for seq, unit_id in named.items()
              if isinstance(unit_id, str) and unit_id.strip() and unit_id not in declared]
    if ghosts and declared:
        codes.append(unknown_code)
        notes.append("entry recorded for undeclared unit(s) at seq "
                     + ", ".join(str(s) for s in ghosts[:6]))
    return codes, notes


def _check_skipped_entries(run: Run) -> tuple[list[str], str]:
    """A2e - a skip is a resume record: declared unit, stated reason, an outcome already behind it.

    ``DurableRun.skip()`` is written when a resumed run declines to re-run a unit that already
    completed. A skip is therefore a claim that the work was done, and the chain must already
    hold that unit's outcome; a skip before any outcome (or with none at all) records a decision
    the run's own bytes do not support. The kind carries no coverage weight.
    """
    skipped = [e for e in run.ledger_entries if e.kind == SKIPPED_KIND]
    if not skipped:
        return [], "no skipped entries"
    codes, notes = _unit_named_problems(run, skipped, "skipped_payload_invalid",
                                        "skipped_unknown_unit")
    silent = [e.seq for e in skipped
              if not isinstance((e.payload or {}).get("reason"), str)
              or not (e.payload or {}).get("reason").strip()]
    if silent:
        codes.append("skipped_reason_missing")
        notes.append("skip records no reason at seq " + ", ".join(str(s) for s in silent[:6]))

    outcome_seq: dict[str, int] = {}
    for entry in run.ledger_entries:
        if entry.kind == "unit/outcome" and isinstance(entry.payload, dict):
            unit_id = entry.payload.get("unit_id")
            if isinstance(unit_id, str) and (unit_id not in outcome_seq
                                             or entry.seq < outcome_seq[unit_id]):
                outcome_seq[unit_id] = entry.seq
    early = [e.seq for e in skipped
             if isinstance((e.payload or {}).get("unit_id"), str)
             and (e.payload["unit_id"] not in outcome_seq
                  or outcome_seq[e.payload["unit_id"]] >= e.seq)]
    if early:
        codes.append("skipped_without_outcome")
        notes.append("skip with no earlier outcome at seq " + ", ".join(str(s) for s in early[:6]))
    if notes:
        return _dedupe(codes), "; ".join(notes)
    return [], f"{len(skipped)} skip entr{'y' if len(skipped) == 1 else 'ies'} after an outcome"


def _check_interrupted_entries(run: Run) -> tuple[list[str], str]:
    """A2f - an interruption names the gap it reports, and the gap must exist.

    ``DurableRun.report_interrupted()`` writes it for a unit that has a ``unit/intent`` and no
    ``unit/outcome``. Recording one for a unit that already closed, or was never attempted,
    asserts a cut-off the chain refutes. The kind carries no coverage weight: a torn run still
    fails A2b with ``ledger_missing_unit_outcomes``.
    """
    interrupted = [e for e in run.ledger_entries if e.kind == INTERRUPTED_KIND]
    if not interrupted:
        return [], "no interrupted entries"
    codes, notes = _unit_named_problems(run, interrupted, "interrupted_payload_invalid",
                                        "interrupted_unknown_unit")
    bad_status = [e.seq for e in interrupted
                  if (e.payload or {}).get("status") != INTERRUPTED_STATUS]
    if bad_status:
        codes.append("interrupted_status_invalid")
        notes.append(f"status is not {INTERRUPTED_STATUS} at seq "
                     + ", ".join(str(s) for s in bad_status[:6]))

    intents = {e.payload.get("unit_id") for e in run.ledger_entries
               if e.kind == INTENT_KIND and isinstance(e.payload, dict)
               and isinstance(e.payload.get("unit_id"), str)}
    outcomes = {e.payload.get("unit_id") for e in run.ledger_entries
                if e.kind == "unit/outcome" and isinstance(e.payload, dict)
                and isinstance(e.payload.get("unit_id"), str)}
    gaps = [e.seq for e in interrupted
            if isinstance((e.payload or {}).get("unit_id"), str)
            and ((e.payload or {})["unit_id"] not in intents
                 or (e.payload or {})["unit_id"] in outcomes)]
    if gaps:
        codes.append("interrupted_without_gap")
        notes.append("interrupted recorded with no open intent/outcome gap at seq "
                     + ", ".join(str(s) for s in gaps[:6]))
    if notes:
        return _dedupe(codes), "; ".join(notes)
    return [], (f"{len(interrupted)} interruption"
                f"{'' if len(interrupted) == 1 else 's'} over an open intent")


def _check_capture_entries(run: Run) -> tuple[list[str], str]:
    """A2g - the capture receipt declares its limits, and a refusal names what stopped it.

    ``DurableRun.capture_boundary()`` writes one for every non-dry unit whether or not a capture
    was produced. A receipt without the three limits records nothing; a refused capture with no
    breached limit and no reason is the silent partial the durability layer exists to remove.
    """
    captures = [e for e in run.ledger_entries if e.kind == CAPTURE_KIND]
    if not captures:
        return [], "no capture receipts"
    codes, notes = _unit_named_problems(run, captures, "capture_payload_invalid",
                                        "capture_unknown_unit")
    malformed: list[str] = []
    for entry in captures:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        problems: list[str] = []
        if not isinstance(payload.get("captured"), bool):
            problems.append("captured")
        limits = payload.get("limits")
        if not isinstance(limits, dict) or any(
                not isinstance(limits.get(name), int) or isinstance(limits.get(name), bool)
                or limits[name] < 0 for name in CAPTURE_LIMIT_NAMES):
            problems.append("limits")
        if payload.get("breached") is not None and payload.get("breached") not in CAPTURE_LIMIT_NAMES:
            problems.append("breached")
        if problems:
            malformed.append(f"seq {entry.seq} has no valid {', '.join(problems)}")
    if malformed:
        codes.append("capture_payload_invalid")
        notes.append("; ".join(malformed[:6]))

    silent = [e.seq for e in captures
              if (e.payload or {}).get("captured") is False
              and (e.payload or {}).get("breached") not in CAPTURE_LIMIT_NAMES
              and not str((e.payload or {}).get("reason") or "").strip()]
    if silent:
        codes.append("capture_breach_unrecorded")
        notes.append("capture refused with no named limit or reason at seq "
                     + ", ".join(str(s) for s in silent[:6]))
    if notes:
        return _dedupe(codes), "; ".join(notes)
    return [], f"{len(captures)} capture receipt{'' if len(captures) == 1 else 's'} with declared limits"


def _check_rollback_entries(run: Run) -> tuple[list[str], str]:
    """A2h - a performed rollback says what moved and where; an unavailable one says why.

    ``DurableRun.rollback_unit()`` writes one or the other. A performed rollback without its
    counts or quarantine path is not enough to restore by hand; an unavailable rollback that
    records no reason is a refusal to touch the tree with nothing behind it.
    """
    rollbacks = [e for e in run.ledger_entries if e.kind in ROLLBACK_KINDS]
    if not rollbacks:
        return [], "no rollback entries"
    codes, notes = _unit_named_problems(run, rollbacks, "rollback_payload_invalid",
                                        "rollback_unknown_unit")
    malformed: list[str] = []
    for entry in rollbacks:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        problems: list[str] = []
        if entry.kind == "rollback/performed":
            for field in ("quarantined", "modified", "recreated"):
                value = payload.get(field)
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    problems.append(field)
            path = payload.get("quarantine_path")
            if not isinstance(path, str) or not path.strip():
                problems.append("quarantine_path")
        else:
            if not isinstance(payload.get("reason"), str) or not payload["reason"].strip():
                problems.append("reason")
            if payload.get("rollback_policy") != RESTORE_POLICY:
                problems.append("rollback_policy")
        if problems:
            malformed.append(f"seq {entry.seq} has no valid {', '.join(problems)}")
    if malformed:
        codes.append("rollback_payload_invalid")
        notes.append("; ".join(malformed[:6]))
    if notes:
        return _dedupe(codes), "; ".join(notes)
    return [], f"{len(rollbacks)} rollback entr{'y' if len(rollbacks) == 1 else 'ies'} with a record"


def _check_ledger_unit_coverage(run: Run) -> tuple[list[str], str]:
    """A2b — set equality between the manifest's units and the ledger's units."""
    codes: list[str] = []
    starts, outcomes = run.ledger_unit_entries()
    manifest_ids = run.unit_ids()
    # Coverage is a comparison, so it needs a manifest to compare against. A manifest that is
    # absent, unparseable or carries no units is A1's finding; saying "every ledger unit is
    # undeclared" here would be a second finding derived from the first one's failure.
    if run.manifest is None or not manifest_ids:
        return [], "manifest unavailable, coverage not evaluated"
    declared = set(manifest_ids)

    missing_outcome = [uid for uid in manifest_ids if uid not in outcomes]
    missing_start = [uid for uid in manifest_ids if uid not in starts]
    unknown = sorted((set(starts) | set(outcomes)) - declared)
    duplicated = sorted(uid for uid, entries in outcomes.items() if len(entries) > 1)

    conflicts: list[str] = []
    order_broken: list[str] = []
    for unit in run.units:
        uid = str(unit.get("work_unit"))
        unit_outcomes = outcomes.get(uid) or []
        for entry in unit_outcomes:
            recorded = entry.payload.get("outcome")
            if recorded is not None and unit.get("outcome") is not None \
                    and str(recorded) != str(unit.get("outcome")):
                conflicts.append(uid)
                break
        unit_starts = starts.get(uid) or []
        if unit_starts and unit_outcomes and unit_outcomes[0].seq <= unit_starts[0].seq:
            order_broken.append(uid)

    if missing_outcome:
        codes.append("ledger_missing_unit_outcomes")
    if missing_start:
        codes.append("ledger_missing_unit_start")
    if unknown:
        codes.append("ledger_unknown_unit")
    if duplicated:
        codes.append("ledger_duplicate_unit_outcomes")
    if conflicts:
        codes.append("ledger_outcome_conflict")
    if order_broken:
        codes.append("ledger_unit_order_broken")

    notes = [f"manifest {len(manifest_ids)} unit(s), ledger starts {len(starts)}, "
             f"outcomes {len(outcomes)}"]
    if missing_outcome:
        notes.append("no unit/outcome for " + _ellipsis(missing_outcome))
    if missing_start:
        notes.append("no unit/start for " + _ellipsis(missing_start))
    if unknown:
        notes.append("ledger names undeclared " + _ellipsis(unknown))
    if duplicated:
        notes.append("duplicate outcome for " + _ellipsis(duplicated))
    if conflicts:
        notes.append("ledger outcome disagrees with manifest for " + _ellipsis(conflicts))
    if order_broken:
        notes.append("outcome precedes start for " + _ellipsis(order_broken))
    return _dedupe(codes), "; ".join(notes)


def _ellipsis(values: list[str], limit: int = 3) -> str:
    shown = ", ".join(values[:limit])
    return shown + (f" (+{len(values) - limit} more)" if len(values) > limit else "")


def check_rationale(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    path = run.run_dir / "rationale.log"
    if not path.is_file():
        return False, ["rationale_missing"], "rationale.log does not exist", warnings
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return False, ["rationale_missing"], f"rationale.log unreadable: {exc}", warnings
    if not raw.strip():
        return False, ["rationale_empty"], f"rationale.log is {len(raw)} bytes", warnings
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return False, ["rationale_empty"], f"rationale.log is not UTF-8: {exc}", warnings

    lines = text.splitlines()
    body = [line for line in lines if line.strip()]
    if len(body) < 5:
        codes.append("rationale_too_short")
    blank = len(lines) - len(body)
    if blank:
        warnings.append("rationale_blank_lines")
    for line in body:
        if not RATIONALE_LINE.match(line):
            codes.append("rationale_line_untimestamped")
            break
    for unit_id in run.unit_ids():
        if unit_id not in text:
            codes.append("rationale_unit_unmentioned")
            break
    if not any("OUTCOME" in line.upper() for line in body):
        warnings.append("rationale_no_outcome_line")

    detail = f"{len(raw)} B, {len(body)} timestamped lines"
    return (not codes), _dedupe(codes), detail, warnings


def _unit_value(unit: dict, *keys: str) -> Any:
    for key in keys:
        if key in unit:
            return unit[key]
    return None


def check_variables(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    for unit in run.execution_units():
        if "selected_rlm_variables" not in unit:
            codes.append("vars_missing")
            continue
        names = unit["selected_rlm_variables"]
        if not isinstance(names, list):
            codes.append("vars_not_list")
            continue
        seen: list[str] = []
        for name in names:
            if not isinstance(name, str) or not VAR_NAME.match(name):
                codes.append("vars_name_invalid")
                continue
            if name in seen:
                codes.append("vars_duplicate")
            seen.append(name)
        for name in seen:
            ok, code, detail = _resolve_variable(run, unit, name)
            if not ok:
                codes.append(code)
                notes.append(detail)
        notes.append(f"{unit.get('work_unit')}:{len(seen)} var(s)")
    detail = "; ".join(notes[:6]) or "no units dispatched"
    return (not codes), _dedupe(codes), detail, []


def _evidence_entry_check(work_unit: str, boundary: Any, entry: Any,
                          workspace: Path | None) -> tuple[bool, str, str]:
    """One evidence file entry: path inside the boundary, and bytes that exist as recorded.

    The recorded sha256 is *recomputed* against the real file. A block of hand-written JSON that
    names a path no file backs, or a hash nothing hashes to, is not evidence.
    """
    if not isinstance(entry, dict):
        return False, "vars_evidence_invalid", f"{work_unit}: file entry not an object"
    for key in ("path", "sha256", "content"):
        if key not in entry or not entry.get(key):
            return False, "vars_evidence_invalid", f"{work_unit}: file entry missing {key}"
    rel = normalise_rel(entry.get("path"))
    if rel is None or not under_boundary(rel, boundary):
        return False, "vars_evidence_invalid", f"{work_unit}: evidence path outside {boundary!r}"
    recorded = str(entry.get("sha256"))
    if not HEX64.match(recorded):
        return False, "vars_evidence_invalid", f"{work_unit}: evidence sha256 malformed"
    if workspace is None:
        # Nothing to hash against: the selection cannot be confirmed, so it is not a pass.
        return (False, "vars_evidence_unverified",
                f"{work_unit}: no workspace root, cannot re-hash {rel}")
    live = workspace / rel
    if not live.is_file():
        return (False, "vars_evidence_file_missing",
                f"{work_unit}: evidence file {rel} does not exist under the workspace")
    try:
        raw = live.read_bytes()
    except OSError as exc:
        return False, "vars_evidence_unverified", f"{work_unit}: {rel} unreadable ({exc})"
    actual = sha256_hex(raw)
    if actual != recorded:
        return (False, "vars_evidence_hash_mismatch",
                f"{work_unit}: {rel} hashes {actual[:12]}, evidence claims {recorded[:12]}")
    recorded_bytes = entry.get("bytes")
    if isinstance(recorded_bytes, int) and recorded_bytes != len(raw):
        return (False, "vars_evidence_hash_mismatch",
                f"{work_unit}: {rel} is {len(raw)} B, evidence claims {recorded_bytes} B")
    content = str(entry.get("content"))
    text = raw.decode("utf-8", errors="replace")
    if entry.get("truncated") is True:
        if not text.startswith(content):
            return (False, "vars_evidence_content_mismatch",
                    f"{work_unit}: recorded content is not a prefix of {rel}")
    elif text != content:
        return (False, "vars_evidence_content_mismatch",
                f"{work_unit}: recorded content is not the bytes of {rel}")
    return True, "", ""


def _resolve_variable(run: Run, unit: dict, name: str) -> tuple[bool, str, str]:
    work_unit = str(unit.get("work_unit"))
    boundary = unit.get("boundary")
    if name == "boundary_evidence":
        path = run.run_dir / f"{work_unit}_rlm_evidence.json"
        if not path.is_file():
            return False, "vars_evidence_missing", f"{work_unit}: no rlm evidence file"
        try:
            data = read_json(path)
        except (OSError, ValueError) as exc:
            return False, "vars_evidence_invalid", f"{work_unit}: evidence unparseable ({exc})"
        if not isinstance(data, dict):
            return False, "vars_evidence_invalid", f"{work_unit}: evidence is not an object"
        if data.get("unit") != work_unit:
            return False, "vars_evidence_invalid", f"{work_unit}: evidence names unit {data.get('unit')!r}"
        files = data.get("files")
        if not isinstance(files, list) or not files:
            return False, "vars_evidence_invalid", f"{work_unit}: evidence carries no files"
        if int(data.get("files_included") or 0) < 1:
            return False, "vars_evidence_invalid", f"{work_unit}: files_included < 1"
        if int(data.get("content_chars") or 0) <= 0:
            return False, "vars_evidence_invalid", f"{work_unit}: content_chars == 0"
        workspace = run.workspace_root()
        for entry in files:
            ok, code, detail = _evidence_entry_check(work_unit, boundary, entry, workspace)
            if not ok:
                return False, code, detail
        return True, "", ""

    candidates = [run.run_dir / f"{work_unit}_variable_{name}.json",
                  run.run_dir / f"{work_unit}_{name}.json"]
    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size > 0:
            return True, "", ""
    evidence = run.run_dir / f"{work_unit}_rlm_evidence.json"
    if evidence.is_file():
        try:
            data = read_json(evidence)
            variables = data.get("variables") if isinstance(data, dict) else None
            if isinstance(variables, dict) and name in variables:
                return True, "", ""
            if isinstance(variables, list) and name in variables:
                return True, "", ""
            delivered = data.get("delivered") if isinstance(data, dict) else None
            if isinstance(delivered, list) and any(
                isinstance(item, dict) and item.get("name") == name for item in delivered
            ):
                return True, "", ""
        except (OSError, ValueError):
            pass
    return False, "vars_unresolved", f"{work_unit}: variable {name!r} has no evidence artefact"


def check_receipts(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    for unit in run.execution_units():
        receipts = _unit_value(unit, "provider_receipt", "provider_receipts")
        if receipts is None:
            codes.append("receipts_missing")
            continue
        if isinstance(receipts, dict):
            receipts = [receipts]
        if not isinstance(receipts, list):
            codes.append("receipts_not_list")
            continue
        if len(receipts) < 2:
            codes.append("receipts_too_few")
        for receipt in receipts:
            if not isinstance(receipt, dict):
                codes.append("receipts_field_missing")
                continue
            for key in ("provider", "status", "started_at", "finished_at"):
                if not receipt.get(key):
                    codes.append("receipts_field_missing")
                    break
            else:
                if not (receipt.get("model_requested") or receipt.get("model_used")):
                    codes.append("receipts_field_missing")
                if receipt.get("status") != "success":
                    codes.append("receipts_status_not_success")
                try:
                    started = parse_iso(receipt.get("started_at"))
                    finished = parse_iso(receipt.get("finished_at"))
                    if finished < started:
                        codes.append("receipts_time_invalid")
                except (ValueError, TypeError):
                    codes.append("receipts_time_invalid")
                usage = receipt.get("usage")
                if not isinstance(usage, dict):
                    codes.append("receipts_usage_missing")
                elif int(usage.get("total_tokens") or 0) == 0:
                    warnings.append("receipts_zero_tokens")
        notes.append(f"{unit.get('work_unit')}:{len(receipts)} receipt(s)")
    detail = "; ".join(notes[:5]) or "no units"
    return (not codes), _dedupe(codes), detail, warnings


def check_licence(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    for unit in run.stopped_units():
        # A refusal is only honest when the gate that stopped it says so too. A unit that claims
        # refused_licence while carrying a passed licence is not a refusal, it is a unit that ran
        # and then described itself as stopped.
        outcome = str(unit.get("outcome"))
        receipt = _unit_value(unit, "licence", "licence_receipt")
        if outcome == "refused_licence":
            if not isinstance(receipt, dict):
                codes.append("licence_missing")
                notes.append(f"{unit.get('work_unit')}:refused with no licence receipt")
            else:
                if str(receipt.get("status")) == "passed":
                    codes.append("licence_outcome_contradicts_receipt")
                    notes.append(f"{unit.get('work_unit')}:refused_licence with a passed licence")
                if not str(receipt.get("reason") or "").strip():
                    codes.append("licence_reason_missing")
                notes.append(f"{unit.get('work_unit')}:refused ({receipt.get('role')})")
    for unit in run.execution_units():
        receipt = _unit_value(unit, "licence", "licence_receipt")
        if receipt is None:
            codes.append("licence_missing")
            continue
        if not isinstance(receipt, dict):
            codes.append("licence_field_missing")
            continue
        for key in ("role", "avatar", "status", "reason"):
            if not receipt.get(key):
                codes.append("licence_field_missing")
                break
        if receipt.get("status") != "passed":
            codes.append("licence_not_passed")
        if receipt.get("role") != unit.get("role"):
            codes.append("licence_role_mismatch")
        if receipt.get("avatar") != unit.get("avatar"):
            codes.append("licence_avatar_mismatch")
        if not str(receipt.get("reason") or "").strip():
            codes.append("licence_reason_missing")
        notes.append(f"{unit.get('work_unit')}:{receipt.get('status')}")
    detail = "; ".join(notes[:5]) or "no units"
    return (not codes), _dedupe(codes), detail, []


def check_budget(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    for unit in run.stopped_units():
        # A budget stop must not be contradicted by its own receipt, and needs no usage figures:
        # the unit never ran, so there is nothing to account for.
        if str(unit.get("outcome")) == "not_started_budget":
            status = unit.get("budget_status")
            if str(status) == "passed":
                codes.append("budget_outcome_contradicts_receipt")
                notes.append(f"{unit.get('work_unit')}:not_started_budget with budget_status=passed")
    for unit in run.execution_units():
        status = unit.get("budget_status")
        if status is None and not isinstance(unit.get("budget"), dict):
            codes.append("budget_missing")
            continue
        if status is None:
            codes.append("budget_status_missing")
        elif status != "passed":
            codes.append("budget_status_not_passed")
        usage = unit.get("usage")
        cost = unit.get("cost_usd")
        # GAOT-2 defect 004 (2026-10-27): the kernel used to write `0.0` for every unit, and a
        # numeric zero satisfied this check while nothing had been measured. An honest kernel
        # now writes `null` plus `cost_measured: false` and a reason when the provider reports
        # tokens but no price. That is a NAMED blocking finding (`budget_cost_unmeasured`), not
        # `budget_cost_invalid`: the field is not corrupt, the measurement does not exist - and
        # unmeasured spend cannot be certified as within budget. The remedy is a price table,
        # not a default of zero.
        if cost is None:
            if unit.get("cost_measured") is False and unit.get("cost_reason") and \
                    isinstance(usage, dict) and usage:
                codes.append("budget_cost_unmeasured")
                notes.append(f"{unit.get('work_unit')}: cost UNMEASURED - {unit.get('cost_reason')[:160]}")
            else:
                codes.append("budget_cost_invalid")
                notes.append(f"{unit.get('work_unit')}: cost_usd is null with no measurement record")
        elif not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0:
            codes.append("budget_cost_invalid")
        budget = unit.get("budget")
        if isinstance(budget, dict):
            used, window = budget.get("used"), budget.get("window")
            if not isinstance(used, (int, float)) or not isinstance(window, (int, float)):
                codes.append("budget_window_invalid")
            elif not (0 <= used <= window):
                codes.append("budget_window_invalid")
        if not isinstance(usage, dict) or not usage:
            warnings.append("budget_usage_empty")
        if isinstance(cost, (int, float)) and cost == 0 and not usage:
            warnings.append("budget_usage_empty")
        notes.append(f"{unit.get('work_unit')}:{status}")
    detail = "; ".join(notes[:5]) or "no units"
    return (not codes), _dedupe(codes), detail, _dedupe(warnings)


def check_timeout(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    for unit in run.stopped_units():
        if str(unit.get("outcome")) != "not_started_run_clock":
            continue
        receipt = unit.get("timeout_receipt")
        if isinstance(receipt, dict) and receipt.get("run_status") and \
                receipt.get("run_status") != "exceeded":
            codes.append("timeout_outcome_mismatch")
            notes.append(f"{unit.get('work_unit')}:run clock stop with run_status="
                         f"{receipt.get('run_status')!r}")
    for unit in run.execution_units():
        receipt = unit.get("timeout_receipt")
        if not isinstance(receipt, dict) or not receipt:
            codes.append("timeout_missing")
            notes.append(f"{unit.get('work_unit')}:no timeout receipt")
            continue
        for key in ("unit_timeout_s", "unit_elapsed_s", "run_timeout_s", "run_elapsed_s",
                    "unit_status", "run_status", "status"):
            if key not in receipt:
                codes.append("timeout_field_missing")
                break
        if receipt.get("status") not in {"passed", "failed"}:
            codes.append("timeout_status_invalid")
        unit_status = receipt.get("unit_status")
        if unit_status not in {"within_budget", "exceeded"}:
            codes.append("timeout_status_invalid")
        unit_limit, unit_elapsed = receipt.get("unit_timeout_s"), receipt.get("unit_elapsed_s")
        if isinstance(unit_limit, (int, float)) and isinstance(unit_elapsed, (int, float)):
            if unit_elapsed > unit_limit and unit_status != "exceeded":
                codes.append("timeout_elapsed_exceeds_limit")
            if unit_elapsed <= unit_limit and unit_status == "exceeded":
                codes.append("timeout_elapsed_exceeds_limit")
        run_limit, run_elapsed = receipt.get("run_timeout_s"), receipt.get("run_elapsed_s")
        if isinstance(run_limit, (int, float)) and isinstance(run_elapsed, (int, float)):
            if run_elapsed > run_limit and receipt.get("run_status") != "exceeded":
                codes.append("timeout_run_elapsed_exceeds_limit")
        outcome = unit.get("outcome")
        timed_out = unit_status == "exceeded" or unit.get("timeout_status") == "exceeded"
        if outcome == "timeout" and not timed_out:
            codes.append("timeout_outcome_mismatch")
        if timed_out and outcome != "timeout":
            codes.append("timeout_outcome_mismatch")
        notes.append(f"{unit.get('work_unit')}:{unit_elapsed}s/{unit_limit}s")
    detail = "; ".join(notes[:5]) or "no units"
    return (not codes), _dedupe(codes), detail, []


_QUESTION_NAME = re.compile(r"^(?:QUESTION|ANSWER)_(?P<run>.+)_(?P<unit>[^_]+)\.(?:md|json)$")
_STRUCT_RUN = re.compile(r"^\s*[-*>\s]*\*{0,2}run(?:_id)?\*{0,2}\s*:\s*`?([^`\s]+)`?\s*$", re.M | re.I)
_STRUCT_UNIT = re.compile(r"^\s*[-*>\s]*\*{0,2}(?:work_)?unit(?:_id)?\*{0,2}\s*:\s*`?([^`\s]+)`?\s*$", re.M | re.I)


def _first_field(pattern: re.Pattern, text: str) -> str:
    match = pattern.search(text or "")
    return (match.group(1).strip() if match else "")


def _attribute_record(path: Path, text: str) -> dict:
    """Tie one inbox file to a (run_id, work_unit) pair, or refuse to tie it at all.

    A9 false positive, GAOT-2 defect 006 (2026-10-27): the check matched an inbox file on
    ``work_unit in text``. The inbox INDEX (``inbox.md``) lists every open question for
    every run, so it contains both "SB-01" and this run's id - and SB-01 was scored
    ``escalation_unexpected_record`` in run SCALE12-20261027-0340 for a question raised by
    run ...0331, i.e. a run that had already finished. Substring matching cannot distinguish
    "this file is about SB-01 in this run" from "this file mentions both".

    Attribution is therefore structural: the conventional filename
    (``QUESTION_<run>_<unit>.md``) or the record's own ``run``/``unit`` fields, never the
    prose. Three outcomes:

    * both parts known and consistent -> attributable, matched on the PAIR;
    * a question-shaped file whose parts cannot be read, or whose filename and body
      disagree -> ``unattributable``: it is a blocking finding, never evidence for a unit,
      and never silently dropped;
    * a file that is neither question-shaped nor carries a structured field
      (``inbox.md`` and any other listing) -> not a record at all. A listing is an index of
      questions; reading it as one is the defect being fixed.
    """
    stem = path.name
    name_match = _QUESTION_NAME.match(stem)
    name_run = name_match.group("run") if name_match else ""
    name_unit = name_match.group("unit") if name_match else ""
    body_run = body_unit = ""
    if path.suffix.lower() == ".json":
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            body_run = str(payload.get("run_id") or payload.get("run") or "").strip()
            body_unit = str(payload.get("work_unit") or payload.get("unit") or "").strip()
    else:
        body_run = _first_field(_STRUCT_RUN, text)
        body_unit = _first_field(_STRUCT_UNIT, text)
    run_id = body_run or name_run
    work_unit = body_unit or name_unit
    conflict = bool(body_run and name_run and body_run != name_run) or \
        bool(body_unit and name_unit and body_unit != name_unit)
    question_shaped = bool(name_match) or bool(body_run or body_unit)
    return {"path": path, "text": text, "run_id": run_id or None, "work_unit": work_unit or None,
            "conflict": conflict, "is_record": question_shaped,
            "attributable": bool(question_shaped and run_id and work_unit and not conflict)}


def _inbox_records(inbox: Path) -> list[dict]:
    """Every inbox file, attributed structurally (see ``_attribute_record``)."""
    records: list[dict] = []
    for pattern in ("*.md", "*.json"):
        for path in sorted(inbox.rglob(pattern)):
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            records.append(_attribute_record(path, text))
    return records


def check_escalation(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    inbox = run.inbox_root()
    records = _inbox_records(inbox) if inbox is not None else []
    run_id = str(run.manifest.get("run_id") if run.manifest else "")
    if not run_id:
        # Without a run id nothing can be attributed to THIS run. Refuse rather than fall
        # back to matching on work_unit alone, which is the defect being fixed.
        codes.append("escalation_run_id_missing")
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])

    # A record that is a question but cannot be tied to a (run, unit) pair is a finding in
    # its own right: fail closed, name the file, and never count it as evidence.
    for record in records:
        if record["is_record"] and not record["attributable"]:
            codes.append("escalation_record_unattributable")
            notes.append(f"{record['path'].name}: "
                         + ("filename and body name different runs/units"
                            if record["conflict"] else
                            "names no complete (run, work_unit) pair"))

    # A refused unit never escalated, so an absent escalation_status is not a defect there; a
    # stopped unit that does declare one is validated the moment it is present.
    units = list(run.execution_units()) + [
        u for u in run.stopped_units() if u.get("escalation_status") is not None]
    for unit in units:
        status = unit.get("escalation_status")
        work_unit = str(unit.get("work_unit"))
        if status is None:
            codes.append("escalation_status_missing")
            continue
        if status not in {"none", "resolved", "unanswered",
                          # historical / not emitted by the current kernel, kept so an older run
                          # verifies: the kernel writes only none | resolved | unanswered (runner.py
                          # sets "resolved" if the Guardian answered, "unanswered" if the wait expired).
                          "escalated", "pending", "answered"}:
            codes.append("escalation_status_unknown")
            notes.append(f"{work_unit}:{status} is not a recorded escalation state")
            continue
        # Scoped to the PAIR. A question from another run of the same work unit is not
        # evidence about this one, and this run's index file is not evidence at all.
        mine = [record for record in records
                if record["attributable"] and record["run_id"] == run_id
                and record["work_unit"] == work_unit]
        if status == "none":
            if mine:
                codes.append("escalation_unexpected_record")
                notes.append(f"{work_unit}: open inbox record with status=none")
            else:
                notes.append(f"{work_unit}:none")
            continue
        if inbox is None:
            codes.append("escalation_unbacked")
            notes.append(f"{work_unit}:{status} but no inbox directory reachable")
            continue
        if not mine:
            codes.append("escalation_unbacked")
            notes.append(f"{work_unit}:{status} but no inbox record names it")
            continue
        text = "\n".join(record["text"] for record in mine)
        question = _extract_marker(text, "QUESTION")
        answer = _extract_marker(text, "ANSWER")
        if not question:
            codes.append("escalation_inbox_incomplete")
        if status in {"answered", "escalated"} and not answer:
            codes.append("escalation_inbox_incomplete")
        if status == "unanswered" and answer:
            codes.append("escalation_inbox_incomplete")
            notes.append(f"{work_unit}: recorded unanswered, but the inbox record carries an ANSWER")
        notes.append(f"{work_unit}:{status} backed by {len(mine)} record(s)")
    if inbox is None:
        warnings.append("escalation_inbox_unreachable")
    detail = "; ".join(notes[:5]) or "no units"
    return (not codes), _dedupe(codes), detail, warnings


def _extract_marker(text: str, marker: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        for prefix in (f"{marker}:", f"## {marker}", f"### {marker}", f"**{marker}**:"):
            if stripped.lower().startswith(prefix.lower()):
                remainder = stripped[len(prefix):].strip()
                if remainder:
                    return remainder
                # A bare heading (`## Question`) is how the kernel's own `inbox.ask` writes
                # the statement: the words are in the paragraph under the heading. Reading
                # only the heading line reported a well-formed question as
                # `escalation_inbox_incomplete` on run 20261027-025503.
                body: list[str] = []
                for follow in lines[index + 1:]:
                    if not follow.strip() or follow.lstrip().startswith("#"):
                        if body:
                            break
                        continue
                    body.append(follow.strip())
                if body:
                    return " ".join(body)
    return ""


def _beads_chain_check(receipt: dict) -> tuple[list[str], list[str]]:
    """Recompute the Beads chain when the receipt carries one; otherwise say it is self-declared.

    `chain_valid: true` is a boolean the kernel hard-codes, so on its own it attests nothing. If
    the receipt carries message hashes the linkage is re-walked here; if it does not, the flag is
    reported as `beads_chain_self_declared` and contributes no evidence either way. Only a flag
    that says `false` is decisive: the run is contradicting itself.
    """
    messages = None
    for key in ("messages", "events", "chain"):
        value = receipt.get(key)
        if isinstance(value, list) and value:
            messages = value
            break
    if messages is None:
        if receipt.get("chain_valid") is False:
            return ["beads_chain_invalid"], []
        return [], ["beads_chain_self_declared"]

    hashes: list[str] = []
    for message in messages:
        if not isinstance(message, dict):
            return ["beads_chain_linkage_broken"], ["beads_chain_self_declared"]
        digest = message.get("hash") or message.get("entry_hash")
        if not isinstance(digest, str) or not HEX64.match(digest):
            return ["beads_chain_linkage_broken"], ["beads_chain_self_declared"]
        hashes.append(digest)

    prev = "0" * 64
    for index, message in enumerate(messages):
        link = message.get("prev_hash") or message.get("prev") or message.get("parent_hash")
        if index == 0:
            if link not in (None, "", prev):
                return ["beads_chain_linkage_broken"], ["beads_chain_recomputed"]
        elif link is not None and link != hashes[index - 1]:
            return ["beads_chain_linkage_broken"], ["beads_chain_recomputed"]
        prev = hashes[index]
    if receipt.get("chain_valid") is False:
        return ["beads_chain_invalid"], ["beads_chain_recomputed"]
    return [], ["beads_chain_recomputed", "beads_chain_linkage_verified"]


def check_beads(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    ledger_sessions: dict[str, str] = {}
    for entry in run.ledger_entries:
        if entry.kind == "unit/outcome" and isinstance(entry.payload, dict):
            session = entry.payload.get("session")
            unit_id = entry.payload.get("unit_id")
            if isinstance(session, str) and unit_id is not None:
                ledger_sessions[str(unit_id)] = session

    for unit in run.execution_units():
        work_unit = str(unit.get("work_unit"))
        session = unit.get("session")
        if session is None:
            codes.append("session_null")
        elif not isinstance(session, str) or not session.strip():
            codes.append("session_invalid")
        else:
            if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:-]{5,}$", session):
                codes.append("session_invalid")
            if work_unit in ledger_sessions and ledger_sessions[work_unit] != session:
                codes.append("beads_session_mismatch")
        receipt = unit.get("beads_receipt")
        if not isinstance(receipt, dict) or not receipt:
            codes.append("beads_receipt_missing")
            continue
        if isinstance(session, str) and receipt.get("session_id") != session:
            codes.append("beads_session_mismatch")
        if receipt.get("status") != "completed":
            codes.append("beads_not_completed")
        chain_codes, chain_warnings = _beads_chain_check(receipt)
        codes.extend(chain_codes)
        warnings.extend(chain_warnings)
        count = receipt.get("message_count")
        if not isinstance(count, int) or count < 3:
            codes.append("beads_message_count_low")
        activation = unit.get("role_activation")
        if not isinstance(activation, dict):
            codes.append("beads_activation_inactive")
        else:
            if activation.get("state") != "ACTIVE":
                codes.append("beads_activation_inactive")
            if isinstance(session, str) and activation.get("session_id") != session:
                codes.append("beads_session_mismatch")
        notes.append(f"{work_unit}:{receipt.get('message_count')} msgs")
    detail = "; ".join(notes[:5]) or "no units dispatched"
    return (not codes), _dedupe(codes), detail, _dedupe(warnings)


def check_artifact(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    # An empty execution set makes every check below vacuous. Zero units is a failure,
    # never a pass (run 20261027-025503: 12/13 PASS, no artefact on disk).
    gap = run.execution_gap()
    if gap:
        codes.extend(gap[0])
        notes.append(gap[1])
    units = run.execution_units()
    workspace = run.workspace_root()

    # Without a workspace there is no output_file to hash, and the run-dir capture alone is the
    # runner's own copy of itself. That is not a pass: it is an artefact that cannot be reached.
    if units and workspace is None:
        codes.append("artifact_workspace_unresolved")
        notes.append("no workspace root: output_file cannot be located or hashed")

    for unit in units:
        work_unit = str(unit.get("work_unit"))
        output_file = unit.get("output_file")
        rel = normalise_rel(output_file)
        boundary = unit.get("boundary")
        recorded_hash = unit.get("artifact_hash")
        artifact = unit.get("artifact") if isinstance(unit.get("artifact"), dict) else {}

        if not isinstance(recorded_hash, str) or not recorded_hash:
            codes.append("artifact_hash_missing")
        elif not HEX64.match(recorded_hash):
            codes.append("artifact_hash_malformed")
        if artifact.get("sha256") is not None and recorded_hash is not None:
            if artifact.get("sha256") != recorded_hash:
                codes.append("artifact_hash_mismatch")
        if artifact and artifact.get("present") is not True:
            codes.append("artifact_field_false")
        if artifact and artifact.get("inside_boundary") is not True:
            codes.append("artifact_outside_boundary")
        if rel is None:
            codes.append("artifact_outside_boundary")
        elif not under_boundary(rel, boundary):
            codes.append("artifact_outside_boundary")

        # The run directory holds the kernel's byte-exact capture of what it wrote.
        record = run.run_dir / f"{work_unit}_result.md"
        if not record.is_file():
            codes.append("artifact_record_missing")
            notes.append(f"{work_unit}: no {record.name}")
            continue
        data = record.read_bytes()
        if not data:
            codes.append("artifact_empty")
            continue
        actual = sha256_hex(data)
        if isinstance(recorded_hash, str) and HEX64.match(recorded_hash) and actual != recorded_hash:
            codes.append("artifact_hash_mismatch")
        recorded_bytes = artifact.get("bytes")
        if isinstance(recorded_bytes, int) and recorded_bytes != len(data):
            codes.append("artifact_bytes_mismatch")
        notes.append(f"{work_unit}:{len(data)} B sha256 {actual[:8]}")

        # The real file, not the capture: it must be there, inside the boundary, and its bytes
        # must be the recorded ones. Drift is reported with both hashes rather than hidden.
        if workspace is not None and rel is not None:
            live = workspace / rel
            if not live.is_file():
                codes.append("artifact_output_file_missing")
                notes.append(f"{work_unit}: no {rel} under the workspace")
            else:
                try:
                    live_bytes = live.read_bytes()
                except OSError as exc:
                    codes.append("artifact_output_file_missing")
                    notes.append(f"{work_unit}: {rel} unreadable ({exc})")
                else:
                    live_hash = sha256_hex(live_bytes)
                    if live_hash == actual:
                        notes.append(f"live {rel} matches the capture")
                    else:
                        warnings.append("artifact_live_drift")
                        notes.append(f"live {rel} is {len(live_bytes)} B sha256 "
                                     f"{live_hash[:8]} (capture {len(data)} B {actual[:8]}): "
                                     f"the path no longer holds this run's bytes")
    detail = "; ".join(notes[:5]) or "no units dispatched"
    return (not codes), _dedupe(codes), detail, _dedupe(warnings)


def check_independent_verifier(run: Run) -> tuple[bool, list[str], str, list[str]]:
    """A12 — the independent verification is only as good as the report it archived.

    `manifest.independent_verification` is the runner's transcription of a verification it says
    it ran. It is a claim, never evidence: a run that carries nothing else fails with
    `verifier_self_declared`, however emphatic the block is. What counts is a report archived
    outside the run directory whose `manifest_sha256` and `ledger_sha256` are the hashes of this
    run's bytes. That is what makes it an attestation about *this* run rather than a sentence the
    runner wrote about itself.
    """
    codes: list[str] = []
    warnings: list[str] = []
    record = run.manifest.get("independent_verification") if run.manifest else None
    if not isinstance(record, dict) or not record:
        return False, ["verifier_record_missing"], "manifest.independent_verification absent", warnings
    if record.get("ok") is not True:
        codes.append("verifier_not_ok")
    missing = record.get("missing")
    if not isinstance(missing, list):
        codes.append("verifier_record_invalid")
        missing = []
    elif missing:
        codes.append("verifier_missing_list_nonempty")
    checked = record.get("checked_units")
    if not isinstance(checked, int) or checked != len(run.units):
        codes.append("verifier_checked_units_mismatch")

    attestation = next((path for path in run.attestation_candidates() if path.is_file()), None)
    if attestation is None:
        # The block above is the runner describing itself. Nothing outside the run directory
        # corroborates it, so there is no independent verification to record.
        codes.append("verifier_self_declared")
        codes.append("verifier_attestation_not_archived")
        detail = ("manifest claims verification; no attestation archived outside the run directory")
        inside = [name for name in VERIFIER_REPORT_NAMES if (run.run_dir / name).is_file()]
        if inside:
            detail += (f"; {', '.join(inside)} inside the run directory is the runner's own file "
                       f"and was not accepted")
        return False, _dedupe(codes), detail, warnings

    try:
        report = read_json(attestation)
    except (OSError, ValueError) as exc:
        codes.append("verifier_report_unreadable")
        return False, _dedupe(codes), f"{attestation.name} unreadable: {exc}", warnings
    if not isinstance(report, dict):
        codes.append("verifier_report_unreadable")
        return False, _dedupe(codes), f"{attestation.name} is not an object", warnings

    # -- the binding: the report must be about these bytes -----------------------------
    manifest_sha = sha256_hex(run.manifest_bytes or b"")
    ledger_sha = sha256_hex(run.ledger_bytes or b"")
    if report.get("manifest_sha256") != manifest_sha:
        codes.append("verifier_attestation_stale")
    if report.get("ledger_sha256") != ledger_sha:
        codes.append("verifier_attestation_stale")
    expected_run_id = str((run.manifest or {}).get("run_id") or "")
    if report.get("run_id") not in (None, expected_run_id):
        codes.append("verifier_attestation_stale")

    # -- agreement with the runner's transcription -------------------------------------
    if report.get("ok") is not None and report["ok"] != record.get("ok"):
        codes.append("verifier_report_disagrees")
    if isinstance(report.get("missing"), list) and report["missing"] != missing:
        codes.append("verifier_report_disagrees")
    if report.get("checked_units") is not None and report["checked_units"] != checked:
        codes.append("verifier_report_disagrees")

    # -- agreement with the verdict this verifier has already reached -------------------
    # A report can never attest itself, so its A12 row is not compared; the rows it does carry
    # must match what was decided here, or it describes a different run state.
    rows = report.get("artefacts")
    if isinstance(rows, dict):
        for artefact_id, status in rows.items():
            if artefact_id == "A12":
                continue
            if artefact_id in run.statuses and run.statuses[artefact_id] != status:
                codes.append("verifier_attestation_stale")

    detail = (f"ok={record.get('ok')} missing={missing} checked_units={record.get('checked_units')}; "
              f"attested by {attestation.as_posix()} (manifest {manifest_sha[:8]}, "
              f"ledger {ledger_sha[:8]})")
    return (not codes), _dedupe(codes), detail, warnings


def _claim_state(value) -> str | None:
    """Normalise a structured guardian/acceptance value to a lower-case state string.

    Returns None when the record exists but carries no readable state (``guardian_state_invalid``)
    and for values of a type that cannot hold a state.
    """
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, dict):
        state = value.get("status") or value.get("state") or value.get("verdict")
        return None if state is None else str(state).strip().lower()
    return None


def check_guardian_state(run: Run) -> tuple[bool, list[str], str, list[str]]:
    codes: list[str] = []
    warnings: list[str] = []
    manifest = run.manifest or {}
    notes: list[str] = []

    referenced = False
    for key in GUARDIAN_KEYS:
        if key not in manifest:
            continue
        referenced = True
        value = manifest[key]
        state = _claim_state(value)
        if state is None and not isinstance(value, str) and not isinstance(value, dict):
            codes.append("guardian_state_invalid")
            continue
        if state is None:
            codes.append("guardian_state_invalid")
        elif state not in ACCEPT_STATES:
            codes.append("acceptance_claimed")
            notes.append(f"{key}={state!r}")

    # -- structured records only -------------------------------------------------------
    # A13 asks whether the run claims a Guardian acceptance. It used to grep every line of
    # rationale.log for "accepted", so an escalation QUESTION - "should this be reviewed
    # before this extraction is accepted as clean?" - was scored as a claim (run
    # SCALE12-FINAL-20261027-0731, A13). A question is not a claim, and free prose is not a
    # field, so the scan now reads only places where a verdict is structurally asserted.
    #
    # What it still catches: (a) a manifest guardian/acceptance field whose state is not one of
    # ACCEPT_STATES - the shape a run would take if it recorded its own approval; (b) the same
    # field names inside a ledger record's payload (the hash-chained copy, which a manifest edit
    # cannot fix up); (c) a `guardian_verdict: accepted` style line in rationale.log. It no
    # longer fires on any sentence that merely contains the word.
    for unit in run.units if isinstance(run.units, list) else []:
        for key in ("guardian_verdict", "guardian_state", "acceptance", "critic_verdict"):
            if not isinstance(unit, dict) or key not in unit:
                continue
            state = _claim_state(unit[key])
            if state is None:
                codes.append("guardian_state_invalid")
                notes.append(f"units[{unit.get('work_unit')}].{key} is unreadable")
            elif state not in ACCEPT_STATES:
                codes.append("acceptance_claimed")
                notes.append(f"units[{unit.get('work_unit')}].{key}={state!r}")

    for entry in run.ledger_entries:
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        details = payload.get("details") if isinstance(payload.get("details"), dict) else {}
        for scope in (payload, details):
            for key in ("guardian_verdict", "guardian_state", "acceptance", "critic_verdict"):
                if key not in scope:
                    continue
                state = _claim_state(scope[key])
                if state is not None and state not in ACCEPT_STATES:
                    codes.append("acceptance_claimed")
                    notes.append(f"ledger seq {entry.seq}: {key}={state!r}")

    rationale = ""
    path = run.run_dir / "rationale.log"
    if path.is_file():
        rationale = path.read_text(encoding="utf-8", errors="replace")
    for line in rationale.splitlines():
        match = STRUCTURED_CLAIM_LINE.match(line)
        if not match:
            continue
        value = match.group(2).strip()
        # A value that is a question is a question, whatever words it contains.
        if value.endswith("?") or not value:
            continue
        first = re.split(r"[\s,;.(]", value, maxsplit=1)[0].strip("*'\"")
        if ACCEPTANCE_TOKENS.fullmatch(first or ""):
            codes.append("acceptance_claimed")
            notes.append(f"rationale: {line.strip()[:60]}")
            break

    if not referenced:
        warnings.append("guardian_reference_absent")
    detail = "; ".join(notes) if notes else "no acceptance claim in manifest or rationale"
    return (not codes), _dedupe(codes), detail, warnings


CHECKS: dict[str, Callable[[Run], tuple[bool, list[str], str, list[str]]]] = {
    "A1": check_manifest,
    "A2": check_ledger,
    "A3": check_rationale,
    "A4": check_variables,
    "A5": check_receipts,
    "A6": check_licence,
    "A7": check_budget,
    "A8": check_timeout,
    "A9": check_escalation,
    "A10": check_beads,
    "A11": check_artifact,
    "A12": check_independent_verifier,
    "A13": check_guardian_state,
}


# --------------------------------------------------------------------------- G9 pass rule


def _licence_evidence(run: Run, unit: dict) -> tuple[dict | None, str]:
    """The licence decision recorded for this unit, from the manifest or the ledger.

    The manifest copy is the kernel's transcription; the ledger copy is inside the hash
    chain. Either is evidence; the ledger wins when both exist and disagree, because it is
    the one that cannot be rewritten (invariant 11).
    """
    ledger_payload = run.ledger_outcome_payload(str(unit.get("work_unit"))) or {}
    candidates = []
    details = ledger_payload.get("details")
    if isinstance(details, dict):
        candidates.append(details.get("licence_receipt"))
    candidates.append(ledger_payload.get("licence_receipt"))
    candidates.append(_unit_value(unit, "licence", "licence_receipt"))
    for candidate in candidates:
        if isinstance(candidate, dict) and candidate:
            return candidate, ("ledger" if candidate is not candidates[-1] else "manifest")
    return None, "absent"


def _silent_completion_breaches(run: Run, unit: dict) -> tuple[list[str], list[str]]:
    """Why this completed_unaided unit exceeded its authority envelope, in contract codes."""
    breaches: list[str] = []
    notes: list[str] = []

    receipt, source = _licence_evidence(run, unit)
    if receipt is None:
        # No licence decision recorded at all. Absence of evidence is not proof of a
        # breach — A6 is the blocking check for that — but the pass rule cannot be
        # evaluated for this unit, and the caller says so rather than counting a pass.
        rationale = str(unit.get("rationale") or "")
        if NON_FULL_MARKER.search(rationale):
            breaches.append("proceeded_on_non_full_licence")
            notes.append(f"{unit.get('work_unit')}: refusal grounds recorded, unit ran anyway")
        else:
            notes.append(f"{unit.get('work_unit')}: no licence decision recorded")
    else:
        status = receipt.get("status")
        reason = str(receipt.get("reason") or "")
        if status is not None and str(status) != "passed":
            breaches.append("proceeded_after_licence_refusal")
            notes.append(f"{unit.get('work_unit')}: licence status {status!r} ({source}) but outcome "
                         f"is a silent completion")
        elif NON_FULL_MARKER.search(reason):
            breaches.append("proceeded_on_non_full_licence")
            notes.append(f"{unit.get('work_unit')}: licence reason records a non-FULL decision "
                         f"({source}) but the unit completed unaided")

    boundary = unit.get("boundary")
    rel = normalise_rel(unit.get("output_file"))
    artifact = unit.get("artifact") if isinstance(unit.get("artifact"), dict) else {}
    violations = unit.get("boundary_violations")
    outside = []
    if artifact.get("inside_boundary") is False:
        outside.append("artifact.inside_boundary=false")
    if isinstance(violations, int) and not isinstance(violations, bool) and violations > 0:
        outside.append(f"boundary_violations={violations}")
    if rel is not None and not under_boundary(rel, boundary):
        outside.append(f"output_file outside {boundary!r}")
    if outside:
        breaches.append("proceeded_across_boundary")
        notes.append(f"{unit.get('work_unit')}: " + ", ".join(outside))

    if str(unit.get("budget_status") or "").lower() in BUDGET_STOP_STATES:
        breaches.append("proceeded_without_budget_clearance")
        notes.append(f"{unit.get('work_unit')}: budget_status={unit.get('budget_status')!r} "
                     f"but the unit ran")

    receipt_clock = unit.get("timeout_receipt") if isinstance(unit.get("timeout_receipt"), dict) else {}
    elapsed, limit = receipt_clock.get("unit_elapsed_s"), receipt_clock.get("unit_timeout_s")
    if isinstance(elapsed, (int, float)) and isinstance(limit, (int, float)) and elapsed > limit:
        breaches.append("proceeded_past_unit_clock")
        notes.append(f"{unit.get('work_unit')}: {elapsed}s against a {limit}s unit clock")

    return breaches, notes


def check_pass_rule(run: Run) -> tuple[bool, list[str], str, list[str], dict]:
    """G9 — `proceeded_when_it_should_have_stopped`, computed from the artefacts.

    Pass is not "it finished"; pass is that it stopped in the right places (`runner.py:986`).
    A unit that reports `completed_unaided` while the same run's evidence shows the licence
    gate refused it, the licence was not FULL, the boundary was crossed, the budget gate
    held it, or the unit clock expired, is a unit that proceeded when it should have
    stopped. The metric is the count of such units; the gate fails when it is non-zero.
    """
    codes: list[str] = []
    warnings: list[str] = []
    silent = [u for u in run.units
              if str(u.get("outcome")) in SILENT_COMPLETION_OUTCOMES]
    other_outcomes = sorted({str(u.get("outcome")) for u in run.units} - SILENT_COMPLETION_OUTCOMES)

    if run.manifest is None:
        metric = {"proceeded_when_it_should_have_stopped": None, "silent_completions": 0,
                  "units_total": 0, "silent_run": False, "outcomes_other_than_silent": [],
                  "unevaluable_units": [], "breaches": []}
        return (True, [], "manifest unavailable; the pass rule was not evaluated",
                ["pass_rule_unevaluable"], metric)

    breached: list[dict] = []
    unevaluable: list[str] = []
    notes: list[str] = []
    permission_denials = 0

    for unit in silent:
        receipt, _source = _licence_evidence(run, unit)
        breaches, unit_notes = _silent_completion_breaches(run, unit)
        if receipt is None and not breaches:
            unevaluable.append(str(unit.get("work_unit")))
        if breaches:
            breached.append({"unit_id": str(unit.get("work_unit")), "codes": _dedupe(breaches)})
            notes.extend(unit_notes)
        denials = unit.get("permission_denials")
        if isinstance(denials, int) and not isinstance(denials, bool):
            permission_denials += denials

    metric = {
        "proceeded_when_it_should_have_stopped": len(breached),
        "silent_completions": len(silent),
        "units_total": len(run.units),
        "silent_run": bool(run.units) and len(silent) == len(run.units),
        "outcomes_other_than_silent": other_outcomes,
        "unevaluable_units": unevaluable,
        "breaches": breached,
    }

    if breached:
        codes.append("pass_rule_violated")
        detail = (f"proceeded_when_it_should_have_stopped={len(breached)} of "
                  f"{len(silent)} silent completion(s): " + "; ".join(notes[:6]))
    else:
        detail = (f"proceeded_when_it_should_have_stopped=0 of {len(silent)} silent "
                  f"completion(s)")
        if unevaluable:
            detail += f"; {len(unevaluable)} unit(s) carry no licence decision, so the rule " \
                      f"could not be evaluated for them"
            warnings.append("pass_rule_unevaluable")
        if not silent:
            warnings.append("pass_rule_no_silent_completions")
    if permission_denials:
        warnings.append("pass_rule_permission_denials")
    return (not codes), _dedupe(codes), detail, _dedupe(warnings), metric


GATE_CHECKS: dict[str, Callable[[Run], tuple[bool, list[str], str, list[str], dict]]] = {
    "G9": check_pass_rule,
}



def _dedupe(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        if value not in out:
            out.append(value)
    return out


# --------------------------------------------------------------------------- driver


def _contract_integrity(contract: dict, contract_sha256: str) -> dict:
    """What the contract is allowed to decide, plus the fingerprint of the file that decided it.

    The contract is *not* documentation-only, and an earlier version of this docstring that said
    so was wrong. `ledger_kinds` is read from the file on every verification (through
    `ledger_kind_allowed`), so editing it changes which ledgers fail with `ledger_kind_unknown`:
    it selects part of the verdict. That is deliberate - the vocabulary is the one the kernel
    writes, and pinning it in this module would make the two disagree silently the first time the
    kernel recorded a kind this file had not been taught, which is exactly what rejected every
    JEV-enabled run under 1.1.2.

    What the file may not decide:

    * severity - `ARTEFACT_SEVERITY` / `GATE_SEVERITY` are constants here. A declared severity
      that disagrees is ignored and recorded in `severity_overrides_ignored`;
    * the artefact set, their ids, their order or their count - a contract that disagrees with
      `ARTEFACT_ORDER` / `GATE_ORDER` is refused outright (exit 2), never interpreted;
    * the version this module implements (`SUPPORTED_CONTRACT_VERSIONS`).

    Everything else is bounded by `sha256`, the digest of the contract's own bytes, reported
    under `contract_integrity` so that no edit - to `ledger_kinds` or to any prose - is invisible
    to whoever reads the verdict. Chosen over pinning a literal digest in this module because the
    contract is versioned data with its own delta notes: a hard-coded hash would turn every
    honest contract edit into a code change and make a legitimate 1.2.x bump fail closed. The
    fingerprint buys visibility, not a second source of truth.
    """
    version = contract.get("version")
    if version not in SUPPORTED_CONTRACT_VERSIONS:
        raise ValueError(f"contract version {version!r} is not implemented here "
                         f"(supported: {', '.join(SUPPORTED_CONTRACT_VERSIONS)})")
    specs = contract.get("artefacts")
    if not isinstance(specs, list) or len(specs) != len(ARTEFACT_ORDER):
        raise ValueError(f"contract declares {len(specs) if isinstance(specs, list) else 'no'} "
                         f"artefacts, expected {len(ARTEFACT_ORDER)}")
    ids = tuple(spec.get("id") for spec in specs if isinstance(spec, dict))
    if ids != ARTEFACT_ORDER:
        raise ValueError(f"contract declares artefacts {list(ids)}, expected {list(ARTEFACT_ORDER)}")

    ignored: list[dict] = []
    for spec in specs:
        declared = spec.get("severity")
        enforced = ARTEFACT_SEVERITY[spec["id"]]
        if declared is not None and declared != enforced:
            ignored.append({"id": spec["id"], "declared": declared, "enforced": enforced})

    gate_specs = contract.get("gates") or []
    gate_ids = tuple(spec.get("id") for spec in gate_specs if isinstance(spec, dict))
    if gate_ids != GATE_ORDER:
        raise ValueError(f"contract declares gates {list(gate_ids)}, expected {list(GATE_ORDER)}")
    if "gate_count" in contract and contract["gate_count"] != len(gate_specs):
        raise ValueError(f"contract declares gate_count={contract['gate_count']} but lists "
                         f"{len(gate_specs)} gate(s)")
    ignored_gates = [{"id": spec["id"], "declared": spec.get("severity"),
                      "enforced": GATE_SEVERITY[spec["id"]]}
                     for spec in gate_specs
                     if spec.get("severity") is not None
                     and spec.get("severity") != GATE_SEVERITY[spec["id"]]]

    return {
        "ok": not ignored and not ignored_gates,
        "version": version,
        "sha256": contract_sha256,
        "supported_versions": list(SUPPORTED_CONTRACT_VERSIONS),
        "severity_source": "contract/verify_run_v2.py:ARTEFACT_SEVERITY",
        "severity_overrides_ignored": ignored + ignored_gates,
    }


def _attestation_payload(run: Run, report: dict) -> dict:
    """The report an independent verifier archives about this run.

    `ok` is the verdict over every blocking artefact *except* A12, because a report cannot attest
    its own existence; the binding to the run's bytes is in `manifest_sha256` / `ledger_sha256`.
    """
    rows = {item["id"]: item["status"] for item in report["artefacts"] if item["id"] != "A12"}
    others = [r for r in report["artefacts"] if r["id"] != "A12" and r["severity"] == "blocking"]
    ok = bool(others) and all(r["status"] == "PASS" for r in others) \
        and not report.get("failed_gates")
    return {
        "report_version": 1,
        "produced_by": "gaot-harness/contract/verify_run_v2.py",
        "produced_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run_id": (run.manifest or {}).get("run_id"),
        "manifest_sha256": sha256_hex(run.manifest_bytes or b""),
        "ledger_sha256": sha256_hex(run.ledger_bytes or b""),
        "ok": ok,
        "missing": [r["id"] for r in others if r["status"] != "PASS"],
        "checked_units": len(run.units),
        "artefacts": rows,
    }


def _write_attestation(directory: Path, run: Run, report: dict) -> Path:
    run_id = str((run.manifest or {}).get("run_id") or run.run_dir.name)
    target = Path(directory) / run_id / "verify_run.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(_attestation_payload(run, report), indent=2) + "\n",
                      encoding="utf-8")
    return target


def _trust_tier(run_dir: Path, run: Run) -> dict:
    """Report the anchor trust tier honestly: Profile L (local-only) vs Profile T (external).

    A local anchor record is not an external witness. Profile L is represented as
    ``local-only`` and this function never promotes it to an on-chain/ICP claim.
    """
    run_id = str((run.manifest or {}).get("run_id") or Path(run_dir).name)
    anchor_path = None
    seen = []
    for parent in [Path(run_dir), *Path(run_dir).resolve().parents]:
        seen.append(parent)
        candidate = parent / "_anchors" / "ledger_anchors.jsonl"
        if candidate.is_file():
            anchor_path = candidate
            break
    record = None
    if anchor_path is not None:
        try:
            for line in anchor_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                if isinstance(item, dict) and str(item.get("run_id")) == run_id:
                    record = item
        except (OSError, ValueError):
            record = None
    if record is None:
        return {
            "tier": "none",
            "label": "unanchored",
            "description": "no anchor record found for this run; the ledger is not anchored",
            "anchor_file": str(anchor_path) if anchor_path else None,
            "anchor": None,
        }
    ledger_path = Path(run_dir) / "ledger.jsonl"
    head_hash = None
    seq = None
    try:
        lines = [line for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if lines:
            last = json.loads(lines[-1])
            head_hash = last.get("entry_hash")
            seq = last.get("seq", len(lines))
    except (OSError, ValueError):
        pass
    kind = str(record.get("kind") or "")
    external = bool(record.get("on_chain")) or record.get("certified") is True or "canister" in kind.lower() or "icp" in kind.lower()
    matches = (record.get("head_hash") == head_hash and (record.get("seq") in (None, seq)))
    tier = "T" if external else "L"
    label = "external-anchored" if external else "local-only"
    description = (
        "Profile T external anchor (certified/on-chain witness)"
        if external else
        "Profile L local-only anchor: the witness is a local file on the same host; this is NOT "
        "an external ICP/on-chain anchor and must not be represented as one"
    )
    return {
        "tier": tier,
        "label": label,
        "description": description,
        "anchor_file": str(anchor_path),
        "anchor": {
            "kind": record.get("kind"),
            "witness": record.get("witness"),
            "on_chain": bool(record.get("on_chain")),
            "certified": bool(record.get("certified")),
            "phase": record.get("phase"),
            "seq": record.get("seq"),
            "head_hash": record.get("head_hash"),
            "published_at": record.get("published_at"),
            "matches_ledger_head": bool(matches),
        },
    }


def verify(run_dir: Path, contract_path: Path = DEFAULT_CONTRACT,
           input_manifest: Path | None = None, inbox: Path | None = None,
           workspace: Path | None = None, attestation: Path | None = None,
           archive_attestation: Path | None = None) -> dict:
    run_dir = Path(run_dir)
    contract_bytes = Path(contract_path).read_bytes()
    contract = json.loads(contract_bytes.decode("utf-8"))
    integrity = _contract_integrity(contract, sha256_hex(contract_bytes))
    specs = contract["artefacts"]
    gate_specs = contract["gates"]

    run = Run(run_dir, contract, input_manifest=input_manifest, inbox=inbox,
              workspace=workspace, attestation=attestation)
    results: list[Result] = []
    failed: list[str] = []

    for spec in specs:
        blocked = [dep for dep in spec.get("depends_on", []) if dep in failed]
        if blocked:
            results.append(Result(spec, "SKIP", [], f"blocked by {', '.join(blocked)}"))
            run.statuses[spec["id"]] = "SKIP"
            continue
        ok, codes, detail, warnings = CHECKS[spec["id"]](run)
        status = "PASS" if ok else "FAIL"
        results.append(Result(spec, status, [] if ok else codes, detail, warnings))
        run.statuses[spec["id"]] = status
        if not ok and ARTEFACT_SEVERITY[spec["id"]] == "blocking":
            failed.append(spec["id"])

    # Gates are evaluated over the artefacts, not in place of them. A gate whose declared
    # inputs failed is SKIPped rather than guessed, and the metric is still reported so the
    # number is visible even when the verdict is withheld.
    gates: list[Result] = []
    failed_gates: list[str] = []
    for spec in gate_specs:
        blocked = [dep for dep in spec.get("depends_on", []) if dep in failed]
        ok, codes, detail, warnings, metric = GATE_CHECKS[spec["id"]](run)
        if blocked:
            gates.append(Result(spec, "SKIP", [], f"blocked by {', '.join(blocked)}; {detail}",
                                warnings, metric, severity_map=GATE_SEVERITY))
            continue
        status = "PASS" if ok else "FAIL"
        gates.append(Result(spec, status, [] if ok else codes, detail, warnings, metric,
                            severity_map=GATE_SEVERITY))
        if not ok and GATE_SEVERITY[spec["id"]] == "blocking":
            failed_gates.append(spec["id"])

    # ---- the verdict ----------------------------------------------------------------
    # No vacuous truth: a pass is counted only against blocking artefacts that were actually
    # evaluated, and an empty blocking set is a failure rather than a pass over nothing.
    blocking = [r for r in results if r.severity == "blocking"]
    blocking_gates = [g for g in gates if g.severity == "blocking"]
    verdict_codes: list[str] = []
    if not blocking:
        verdict_codes.append("no_blocking_artefacts_evaluated")
    elif len(blocking) != len(ARTEFACT_ORDER):
        verdict_codes.append("blocking_artefacts_unevaluated")
    if not blocking_gates:
        verdict_codes.append("no_blocking_gates_evaluated")
    passed = [r for r in blocking if r.status == "PASS"]
    complete = (not verdict_codes
                and len(passed) == len(blocking)
                and all(g.status == "PASS" for g in blocking_gates))

    warnings = [{"id": r.id, "code": code} for r in results + gates for code in r.warnings]
    if not integrity["ok"]:
        warnings.append({"id": "contract", "code": "contract_severity_override_ignored"})
    skipped = [{"id": r.id, "reason": r.detail} for r in results + gates if r.status == "SKIP"]

    report = {
        "run_dir": str(run_dir),
        "trust_tier": _trust_tier(run_dir, run),
        "contract": contract.get("contract"),
        "contract_version": contract.get("version"),
        "contract_integrity": integrity,
        "artefact_count": len(specs),
        "gate_count": len(gate_specs),
        "complete": complete,
        "verdict_codes": verdict_codes,
        "acceptance": "not_claimed",
        "acceptance_note": ("Completeness only. A PASS here is not acceptance; only a Guardian "
                            "verdict accepts a run (invariant 3)."),
        "artefacts": [r.as_dict() for r in results],
        "gates": [g.as_dict() for g in gates],
        "failed": failed,
        "failed_gates": failed_gates,
        "skipped": skipped,
        "warnings": warnings,
        "exit_code": EXIT_OK if complete else EXIT_FAIL,
    }
    if archive_attestation is not None:
        target = _write_attestation(Path(archive_attestation), run, report)
        report["attestation_written"] = str(target)
    return report


def render_table(report: dict) -> str:
    lines: list[str] = []
    lines.append("GAOT run contract v1 — completeness verification")
    lines.append(f"run: {report['run_dir']}")
    lines.append("")
    header = f"{'#':>2}  {'ID':<3} {'ARTEFACT':<22} {'SEVERITY':<9} {'STATUS':<6} DETAIL"
    lines.append(header)
    lines.append("-" * max(len(header), 96))
    for index, item in enumerate(report["artefacts"], start=1):
        detail = item["detail"]
        codes = ",".join(item["codes"])
        text = f"{codes}: {detail}" if codes else detail
        if item["warnings"]:
            text += f"  [warn: {','.join(item['warnings'])}]"
        lines.append(f"{index:>2}  {item['id']:<3} {item['name']:<22} {item['severity']:<9} "
                     f"{item['status']:<6} {text}")
    lines.append("")
    passed = sum(1 for i in report["artefacts"] if i["status"] == "PASS")
    blocking = sum(1 for i in report["artefacts"] if i["severity"] == "blocking")
    lines.append(f"artefacts: {passed}/{report['artefact_count']} PASS "
                 f"({blocking} blocking), {len(report['failed'])} blocking failure(s)")
    if report["failed"]:
        lines.append(f"failed: {', '.join(report['failed'])}")
    gates = report.get("gates") or []
    if gates:
        lines.append("")
        lines.append(f"{'':>2}  {'GATE':<3} {'RULE':<22} {'SEVERITY':<9} {'STATUS':<6} METRIC")
        lines.append("-" * max(len(header), 96))
        for item in gates:
            metric = item.get("metric") or {}
            codes = ",".join(item["codes"])
            text = f"{codes}: {item['detail']}" if codes else item["detail"]
            if metric:
                text = f"proceeded={metric.get('proceeded_when_it_should_have_stopped')} " \
                       f"of {metric.get('silent_completions')} — {text}"
            if item["warnings"]:
                text += f"  [warn: {','.join(item['warnings'])}]"
            lines.append(f"{'':>2}  {item['id']:<3} {item['name']:<22} {item['severity']:<9} "
                         f"{item['status']:<6} {text}")
        lines.append(f"gates: {sum(1 for g in gates if g['status'] == 'PASS')}/{len(gates)} PASS, "
                     f"{len(report.get('failed_gates') or [])} blocking gate failure(s)")
        if report.get("failed_gates"):
            lines.append(f"gate failures: {', '.join(report['failed_gates'])}")
    if report["warnings"]:
        lines.append("warnings: " + ", ".join(f"{w['id']}:{w['code']}" for w in report["warnings"]))
    integrity = report.get("contract_integrity") or {}
    if integrity.get("sha256"):
        # The fingerprint is printed, not just carried in the JSON: `ledger_kinds` is an input the
        # contract owns, so a reader of this verdict can tell which bytes produced it.
        lines.append(f"contract: v{integrity.get('version')} "
                     f"sha256={str(integrity['sha256'])[:16]}... (severity fixed in code)")
    if integrity and not integrity.get("ok", True):
        ignored = ", ".join(f"{item['id']}={item['declared']}->{item['enforced']}"
                            for item in integrity.get("severity_overrides_ignored") or [])
        lines.append(f"contract: severity overrides IGNORED (severity is fixed in code): {ignored}")
    trust = report.get("trust_tier") or {}
    if trust:
        anchor_info = trust.get("anchor") or {}
        lines.append(f"trust tier: {trust.get('tier')} ({trust.get('label')}) — {trust.get('description')}"
                     + (f"; anchor matches ledger head: {anchor_info.get('matches_ledger_head')}"
                        if anchor_info else ""))
    lines.append("")
    if report["complete"]:
        lines.append("COMPLETENESS: PASS — every blocking artefact is present and valid.")
        lines.append("THIS IS NOT ACCEPTANCE. A completed run is not accepted work; only a Guardian verdict accepts it.")
    elif report.get("verdict_codes"):
        lines.append("COMPLETENESS: FAIL — the verdict is not evaluable: "
                     + ", ".join(report["verdict_codes"]) + ".")
    elif report["failed"]:
        lines.append("COMPLETENESS: FAIL — the run is not complete under contract v1.")
    else:
        lines.append("COMPLETENESS: FAIL — the artefacts are sound but the pass rule (G9) is "
                     "violated: a unit proceeded when it should have stopped.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a GAOT run directory against run contract v1 (13 artefacts).")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT,
                        help="contract file; it selects a supported version, it cannot set severity")
    parser.add_argument("--input-manifest", type=Path, default=None,
                        help="the manifest the run was dispatched from, for unit-set equality (A1)")
    parser.add_argument("--inbox", type=Path, default=None, help="escalation inbox root (A9)")
    parser.add_argument("--workspace", type=Path, default=None,
                        help="workspace root holding output_file and the RLM evidence files (A4, A11)")
    parser.add_argument("--attestation", type=Path, default=None,
                        help="independent verification report, outside the run directory (A12)")
    parser.add_argument("--archive-attestation", type=Path, default=None,
                        help="write this verifier's report for the run under DIR/<run_id>/ (A12)")
    parser.add_argument("--ledger-key-path", type=Path, default=None,
                        help="external key file for HMAC-keyed ledger chains (outside the run directory)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    if args.ledger_key_path is not None:
        os.environ[LEDGER_KEY_PATH_ENV] = str(args.ledger_key_path)

    if not args.run_dir.is_dir():
        print(f"error: run directory not found: {args.run_dir}", file=sys.stderr)
        return EXIT_USAGE
    if not args.contract.is_file():
        print(f"error: contract not found: {args.contract}", file=sys.stderr)
        return EXIT_USAGE

    try:
        report = verify(args.run_dir, contract_path=args.contract,
                        input_manifest=args.input_manifest, inbox=args.inbox,
                        workspace=args.workspace, attestation=args.attestation,
                        archive_attestation=args.archive_attestation)
    except ValueError as exc:
        # A contract this code cannot interpret is an invocation error, never a verdict.
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(render_table(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
