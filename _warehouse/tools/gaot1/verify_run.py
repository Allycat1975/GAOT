"""Independent GAOT evidence verifier.

This module reads the generated manifest and retained files; it does not call the provider and
does not trust the runner's summary alone. It is intentionally separate from dispatch code so a
worker cannot self-certify its own completion.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from _warehouse.tools.gaot1_durability.durability import ResumeIndex, RunLedger
from _warehouse.tools.system_health.beads_session_store import resume_session


def verify_manifest(run_dir: Path, manifest: dict[str, Any], workspace_root: Path | None = None) -> dict[str, Any]:
    """Verify one run: chain, run/end, manifest binding, then the per-unit completion contract.

    THE INVERTED SHORT-CIRCUIT (2026-10-27, verified). The dry-run branch read::

        if manifest.get("dry_run") is not False:      # absent -> None is not False -> True
            return {"ok": True, "missing": [], ...}

    so DELETING the ``dry_run`` key from manifest.json - the exact edit the chain, run/end and
    fingerprint checks exist to catch - returned ok=True with no findings at all, and it sat
    ABOVE the ledger block so all three checks were skipped. A run whose ledger.jsonl had been
    deleted verified ok=true.

    Two changes, both fail-closed:

    * the dry-run state must be an explicit boolean. A dry run is ``dry_run is True``;
      absent, null, or a string is AMBIGUOUS and is refused as
      ``run.dry_run_flag_missing``, because the flag is also what decides whether a
      completion contract applies at all;
    * chain validity, run/end and the manifest fingerprint are ALWAYS checked - they are
      evidence about the run directory, not about the units - and only the per-unit
      completion contract is suppressed for a dry run.

    THE FINGERPRINT THAT COULD NEVER MATCH (2026-10-27, measured on a keyed run). The
    fingerprint recorded at ``run/start`` describes the INPUT manifest, while
    ``run_dir/manifest.json`` is the OUT manifest (unit records, started, finished) that the
    runner writes at the end. Recorded 99113e5e... (= the input), on-disk 3aea54ed... (= the
    out manifest), so every non-dry run reported ``run.manifest_fingerprint_match`` and the
    runner printed ``independent verifier: BLOCKED``. A control that fails 100% of runs
    cannot detect the 1% it exists for. The runner now persists the fingerprinted input
    manifest verbatim as ``manifest.at_start.json``, and that file is the comparison subject.
    When it is absent the on-disk manifest is used as a fallback AND the fallback is named
    (``run.manifest_start_absent``): the two manifests are not the same document, so a
    silent fallback would hide the ambiguity it just introduced.
    """
    missing: list[str] = []
    units = manifest.get("units") or []
    dry_run = manifest.get("dry_run")
    dry_run_confirmed = dry_run is True
    if not isinstance(dry_run, bool):
        missing.append("run.dry_run_flag_missing")
    # RULING: root-of-trust-chain-plus-provider-2026-10-27
    # A self-consistent ledger file is no longer evidence: the chain is HMAC-keyed, and a
    # legacy (unkeyed) ledger is declared unkeyed rather than passing silently. The
    # fingerprint recorded at run/start is required, because without it manifest.json can be
    # rewritten after the run and the units re-graded. These checks are about the RUN
    # DIRECTORY, so they do not depend on a workspace and are never skipped.
    ledger = RunLedger(Path(run_dir))
    legacy_ok = os.environ.get("GAOT_LEDGER_LEGACY_OK") == "1"
    chain = ledger.verify(legacy_ok=legacy_ok)
    # RULING: corpus-legacy-verdict-tier-2026-10-27
    chain_unkeyed = getattr(chain, "status", None) == "chain_unkeyed"
    if not chain.ok:
        missing.append(f"run.ledger_chain:{chain.refusal}")
    elif not ledger.has_run_end():
        # A VALID chain with no run/end: the run never finished. Reporting this through
        # `chain.refusal` printed the bare string None, reintroducing exactly the unreadable
        # boolean the split was meant to remove.
        missing.append("run.run_end_absent")
    # A chain that VALIDATES but was never keyed is its own tier, not a failure. It is
    # consistent and NOT tamper-evident: anyone who can write the file can recompute it from
    # genesis. Reporting it with the same `failed` as a tampered chain destroys the
    # discriminator exactly where the run corpus is used as evidence - 109 non-dry runs
    # predate the key, and if all 109 read "failed" then "failed" stops meaning anything.
    # The tier is reachable only through the explicit archive lever; without that lever the
    # chain does not validate at all and remains a named refusal.
    legacy_only = bool(chain.ok and chain_unkeyed)
    if chain_unkeyed and not legacy_only:
        missing.append("run.ledger_unkeyed")
    recorded = ledger.manifest_fingerprint()
    start_manifest_path = Path(run_dir) / "manifest.at_start.json"
    subject: dict[str, Any] | None = None
    legacy_declarations: list[str] = []
    if start_manifest_path.is_file():
        try:
            loaded = json.loads(start_manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            missing.append(f"run.manifest_start_unreadable:{type(exc).__name__}")
            loaded = None
        if isinstance(loaded, dict):
            subject = loaded
    elif legacy_only:
        # The run predates `manifest.at_start.json`. Comparing the recorded fingerprint
        # against the OUT manifest would be comparing it to a document it never described,
        # which is how this control failed every historical run with the same message it
        # would use for real tampering. For a legacy chain the binding is UNVERIFIABLE, and
        # it says so, instead of reporting a mismatch it cannot substantiate.
        legacy_declarations.append("manifest_start_absent_legacy")
    else:
        missing.append("run.manifest_start_absent")
    if recorded is not None and subject is not None:
        if recorded != ResumeIndex.manifest_fingerprint(subject):
            missing.append("run.manifest_fingerprint_match")
    if not (Path(run_dir) / "rationale.log").is_file():
        missing.append("run.rationale.log")

    if not dry_run_confirmed:
        successful_units = 0
        for index, unit in enumerate(units):
            if unit.get("outcome") != "completed_unaided":
                continue
            successful_units += 1
            prefix = f"units[{index}]"
            for key in ("session", "packet_id", "selected_rlm_variables", "context_mode",
                        "provider_receipts", "beads_receipt", "licence_receipt",
                        "role_activation", "artifact_hash", "artifact", "budget_status", "timeout_status",
                        "escalation_status"):
                if key not in unit:
                    missing.append(f"{prefix}.{key}")
            if unit.get("session") is None:
                missing.append(f"{prefix}.session_id_non_null")
            if unit.get("context_mode") not in {"selected", "omitted"}:
                missing.append(f"{prefix}.context_mode")
            marker = unit.get("role_activation", {})
            if marker.get("state") != "ACTIVE" or marker.get("session_id") != unit.get("session"):
                missing.append(f"{prefix}.role_activation_binding")
            receipts = unit.get("provider_receipts", [])
            if len(receipts) < 2 or any(item.get("status") != "success" for item in receipts):
                missing.append(f"{prefix}.planner_and_worker_provider_receipts")
            beads = unit.get("beads_receipt", {})
            if beads.get("status") != "completed" or not beads.get("chain_valid"):
                missing.append(f"{prefix}.closed_valid_beads")
            artifact = unit.get("artifact", {})
            if not artifact.get("present") or not artifact.get("inside_boundary"):
                missing.append(f"{prefix}.bounded_artifact")
            if unit.get("boundary_violations") != 0:
                missing.append(f"{prefix}.boundary_violations_zero")
            if unit.get("budget_status") != "passed":
                missing.append(f"{prefix}.budget_receipt")
            if unit.get("timeout_status") != "within_budget":
                missing.append(f"{prefix}.timeout_receipt")
            if unit.get("escalation_status") != "none":
                missing.append(f"{prefix}.escalation_receipt")
            if workspace_root is not None:
                artifact_path = Path(workspace_root) / str(unit.get("output_file", ""))
                if not artifact_path.is_file():
                    missing.append(f"{prefix}.artifact_file")
                else:
                    actual_hash = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
                    if actual_hash != unit.get("artifact_hash"):
                        missing.append(f"{prefix}.artifact_hash_match")
                try:
                    session = resume_session(Path(workspace_root), str(unit["session"]))
                    roles = [item.get("role") for item in session["messages"]]
                    if session.get("status") != "completed" or roles.count("operator") != 1 or roles.count("worker") < 2:
                        missing.append(f"{prefix}.beads_message_contract")
                except (OSError, KeyError, ValueError, RuntimeError):
                    missing.append(f"{prefix}.beads_session_readable")
        if units and successful_units == 0:
            missing.append("run.no_completed_unaided_unit")
    verdict = "failed" if missing else ("verified_unkeyed_legacy" if legacy_only else "verified")
    if dry_run_confirmed:
        verdict = "dry_run"
    result: dict[str, Any] = {"ok": not missing, "missing": missing,
                              "verdict": verdict,
                              # True only when the record is consistent AND keyed. An unkeyed
                              # legacy chain is consistent without being tamper-evident, and
                              # a consumer that reads this field cannot mistake one for the
                              # other even when `ok` is true.
                              "tamper_evidence": not missing and not legacy_only,
                              "declarations": ((["chain_unkeyed"] + legacy_declarations)
                                               if legacy_only else []),
                              # NOT len(units): the per-unit contract runs only for
                              # `completed_unaided`, so reporting every unit claimed a contract
                              # check on units that were never examined (containment finding C3
                              # on RUN-20261104-090003: 4 reported, 2 actually checked).
                              "checked_units": (successful_units if not dry_run_confirmed
                                                else 0),
                              "unchecked_units": [u.get("work_unit") for u in units
                                                  if u.get("outcome") != "completed_unaided"],
                              "dry_run": dry_run_confirmed,
                              "verified_completion": not dry_run_confirmed}
    if dry_run_confirmed:
        # A dry run dispatches nothing, so it can never satisfy a completion contract - but
        # "cannot be certified" is not "failed". The contract is reported as not applicable
        # and verified_completion stays False, so no consumer can read a dry run as a
        # verified completion. The chain checks above still applied.
        result["note"] = "dry run: no completion claimed, completion contract not applicable"
    return result


def verify_run(run_dir: Path) -> dict[str, Any]:
    manifest_path = Path(run_dir) / "manifest.json"
    if not manifest_path.is_file():
        return {"ok": False, "missing": ["manifest.json"], "checked_units": 0}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "missing": [f"manifest unreadable: {exc}"], "checked_units": 0}
    # A copy tested outside <tool>/runs/ used to crash here with IndexError.
    resolved = Path(run_dir).resolve()
    workspace_root = (resolved.parents[4] if len(resolved.parents) > 4
                      else WORKSPACE_ROOT)
    return verify_manifest(Path(run_dir), manifest, workspace_root)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_run(args.run_dir), indent=2))
