"""Run counterfactual variants sequentially, resumably, one JSONL row per RUN.

RESUMABILITY
------------
Each RUN writes ``results/<variant_id>.rep<k>.json`` the moment it finishes, and each variant gets
a ``results/<variant_id>.json`` summary naming its repeats. A re-run SKIPS any run whose result
file exists, so an interrupted experiment continues instead of restarting - and ``matrix.jsonl`` is
rebuilt from the result files at the end, so a resumed run cannot produce duplicate rows or a
partly-written matrix. A variant is complete when it has all ``--repeats`` rows.

REPEATS
-------
The worker is a nondeterministic LLM: ONE run per variant cannot carry a label, because a flip on
re-run would change NECESSARY into IRRELEVANT. ``--repeats N`` runs every variant N times, each
repeat under its OWN run id (``<run_id>``, ``<run_id>-rep2``, ...) because the kernel refuses a run
directory or Beads session that already exists, and each repeat gets its own row. ``labels.py``
aggregates them by majority and reports the spread; a disagreement becomes UNSTABLE rather than
being voted away.

Between repeats the delivered artefact is MOVED to ``<variant_dir>/artefacts/rep<k>.md`` and the
boundary is left holding exactly the variant's file set. That is not tidiness: the kernel excludes
a unit's own output from its evidence, so a boundary carrying the previous repeat's answer is a
different treatment - and for EMPTY (a boundary that would then hold only its own output) it is a
hard ``boundary_self_contaminated`` error on repeat 2. The artefact is preserved, not deleted; the
row records where it went.

VALIDITY COMES FROM THE CONTRACT, NEVER FROM A VIBE
---------------------------------------------------
``artefact_valid`` is not "the file exists" and not "the reply contains a heading". It is
``verify_manifest`` - the repo's independent verifier, which is the same function the kernel
itself calls at the end of a run - restricted to this unit's own checks:

    session / packet_id / provider_receipts / beads_receipt / role_activation / artifact /
    artifact_hash / artifact_file / boundary_violations_zero / budget_receipt / timeout_receipt /
    escalation_receipt

``verify_run_v2.py`` and ``run_contract.json`` do not exist in this repo; ``verify_run.py`` is the
only contract module present, so that is what is used, and its version is recorded per row so a
later swap is visible in the matrix rather than silent.

NOTHING IS DROPPED
------------------
A variant that cannot run gets a row saying so: ``outcome="driver_error"`` or ``"no_manifest"``,
``artefact_valid=null``, and ``failure_kind`` naming the failure. A run that errored is NOT
evidence of unimportance - ``labels.py`` turns it into UNKNOWN, never IRRELEVANT.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

GENESIS_ROOT = Path(__file__).resolve().parents[4]
if str(GENESIS_ROOT) not in sys.path:
    sys.path.insert(0, str(GENESIS_ROOT))

from _warehouse.tools.jev.counterfactual import variants as variants_mod  # noqa: E402

KERNEL = GENESIS_ROOT / "_warehouse" / "tools" / "gaot1" / "runner.py"
CONTRACT_MODULE = GENESIS_ROOT / "_warehouse" / "tools" / "gaot1" / "verify_run.py"
RUNS_DIR = GENESIS_ROOT / "_warehouse" / "tools" / "gaot1" / "runs"

#: The per-unit keys ``verify_manifest`` requires. Kept here only for reporting which ones were
#: missing; the verdict itself is always the verifier's.
UNIT_CONTRACT_KEYS = (
    "session", "packet_id", "selected_rlm_variables", "context_mode", "provider_receipts",
    "beads_receipt", "licence_receipt", "role_activation", "artifact_hash", "artifact",
    "budget_status", "timeout_status", "escalation_status",
)

_BRACKET = re.compile(r"\[([^\]\n]{3,140})\]")


def sha256_of(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def contract_verdict(run_dir: Path, root: Path | None = None) -> dict[str, Any]:
    """Call the repo's verifier on this run dir. Returns the raw verdict plus a unit split."""
    root = Path(root or GENESIS_ROOT)
    sys.path.insert(0, str(root / "_warehouse" / "tools" / "gaot1"))
    from verify_run import verify_manifest  # noqa: PLC0415  (path set above)

    manifest_path = Path(run_dir) / "manifest.json"
    if not manifest_path.is_file():
        return {"ok": False, "missing": ["manifest.json"], "unit_missing": ["manifest.json"],
                "run_missing": [], "verifier": "verify_run.verify_manifest", "applicable": False}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verdict = verify_manifest(Path(run_dir), manifest, root)
    missing = list(verdict.get("missing") or [])
    unit_missing = [m for m in missing if m.startswith("units[")]
    run_missing = [m for m in missing if not m.startswith("units[")]
    return {**verdict, "unit_missing": unit_missing, "run_missing": run_missing,
            "verifier": "verify_run.verify_manifest",
            "verifier_sha256": sha256_of(CONTRACT_MODULE),
            "applicable": verdict.get("dry_run") is False}


def _usage(record: Mapping[str, Any]) -> dict[str, Any]:
    usage = record.get("usage") or {}
    return {"tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens"),
            "tokens_total": usage.get("total_tokens"), "usage_measured": record.get("usage_measured"),
            "models": usage.get("models") or []}


def citation_diagnostics(artefact: Path, included: Sequence[str]) -> dict[str, Any]:
    """DIAGNOSTIC ONLY - never a label.

    Counts bracketed citations in the artefact that name a file in this variant's subset versus
    one that does not. It is here because the contract validates SHAPE (headings, table, length),
    so a unit can pass with no evidence at all; this number shows whether the text was grounded
    even when the contract says "valid". It is reported beside the label, never used to compute it.
    """
    try:
        text = artefact.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"citations_in_subset": None, "citations_out_of_subset": None,
                "citation_detail": "artefact unreadable"}
    names = {name: Path(name).name for name in included}
    in_subset, out_subset = set(), set()
    for token in _BRACKET.findall(text):
        cleaned = token.strip().strip("`").split(":")[0].strip()
        matched = [name for name, base in names.items() if base and base in cleaned]
        if matched:
            in_subset.update(matched)
        elif "/" in cleaned or cleaned.lower().endswith((".md", ".json", ".txt")):
            out_subset.add(cleaned[:80])
    return {"citations_in_subset": len(in_subset), "citations_out_of_subset": len(out_subset),
            "citations_out_of_subset_examples": sorted(out_subset)[:5]}


def collect_row(variant: Mapping[str, Any], *, exp_dir_rel: str, root: Path,
                duration_s: float, runner_exit: int | None,
                driver_error: str | None = None) -> dict[str, Any]:
    """Turn one finished (or failed) variant run into a matrix row. Never raises on bad input."""
    run_dir = RUNS_DIR / variant["run_id"]
    out_abs = root / variant["output_file"]
    row: dict[str, Any] = {
        "variant_id": variant["variant_id"], "kind": variant["kind"], "unit": variant["unit"],
        "files_included": list(variant["files_included"]),
        "files_excluded": list(variant.get("files_excluded") or []),
        "tokens_in": None, "tokens_out": None, "tokens_total": None, "usage_measured": None,
        "outcome": None, "artefact_path": variant["output_file"], "artefact_sha256": None,
        "artefact_valid": None, "duration_s": round(duration_s, 2), "model": None,
        "failure_kind": None, "run_id": variant["run_id"], "experiment_dir": exp_dir_rel,
        "contract_missing": [], "contract_run_missing": [], "contract_ok": None,
        "contract_verifier_sha256": None, "runner_exit": runner_exit,
        "unit_elapsed_s": None, "boundary": variant["boundary"], "notes": [],
    }
    if driver_error:
        row.update({"outcome": "driver_error", "failure_kind": driver_error})
        row["notes"].append(f"driver error: {driver_error}")
        if "timed out" in driver_error.lower():
            row["failure_kind"] = "driver_timeout"
            row["outcome"] = "driver_timeout"
        return row

    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        row.update({"outcome": "no_manifest", "failure_kind": "runner_wrote_no_manifest",
                    "contract_ok": False})
        row["notes"].append(f"kernel produced no manifest.json in {run_dir} (exit {runner_exit})")
        return row

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    record = (manifest.get("units") or [{}])[0]
    verdict = contract_verdict(run_dir, root)
    usage = _usage(record)
    row.update({
        "outcome": record.get("outcome"), "tokens_in": usage["tokens_in"],
        "tokens_out": usage["tokens_out"], "tokens_total": usage["tokens_total"],
        "usage_measured": usage["usage_measured"],
        "model": ",".join(usage["models"]) or record.get("worker"),
        "unit_elapsed_s": record.get("elapsed_s"),
        "contract_missing": verdict.get("unit_missing") or [],
        "contract_run_missing": verdict.get("run_missing") or [],
        "contract_ok": verdict.get("ok"), "contract_verifier_sha256": verdict.get("verifier_sha256"),
    })
    artefact = record.get("artifact") or {}
    row["artefact_sha256"] = artefact.get("sha256") or sha256_of(out_abs)
    row["artefact_bytes"] = artefact.get("bytes")
    row["artefact_present"] = bool(artefact.get("present"))
    # THE VERDICT: contract-verified artefact AND the kernel's own completed outcome. A unit that
    # escalated or refused is not a valid completion even if a file was persisted.
    unit_missing = row["contract_missing"]
    row["artefact_valid"] = bool(
        verdict.get("applicable") is True and not unit_missing
        and record.get("outcome") == "completed_unaided"
        and artefact.get("present") is True and out_abs.is_file()
        and row["artefact_sha256"] == artefact.get("sha256"))
    if not row["artefact_valid"]:
        row["failure_kind"] = (
            record.get("outcome") if record.get("outcome") != "completed_unaided"
            else "contract:" + ";".join(unit_missing[:4]))
    row["notes"].append(f"kernel independent_verification={bool(record.get('outcome'))}")
    row.update(citation_diagnostics(out_abs, variant["files_included"]))
    return row


def _session_id_for(run_id: str, work_unit: str, attempt: int = 1) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]", "_", f"gaot-{run_id}-{work_unit}-attempt-{attempt}")
    return value if len(value) <= 80 else f"gaot-{hashlib.sha256(value.encode()).hexdigest()[:40]}"


def _session_taken(run_id: str, work_unit: str) -> bool:
    """Does the durable Beads layer already hold this session?

    It cannot be reused: ``create_session`` refuses a session whose activation marker changes, and
    raising ``PermissionError`` mid-dispatch is how a retry used to vanish without a manifest.
    """
    try:
        from _warehouse.tools.system_health.beads_session_store import resume_session  # noqa: PLC0415

        resume_session(GENESIS_ROOT, _session_id_for(run_id, work_unit))
        return True
    except Exception:  # noqa: BLE001 - any failure to read it means it is not there to collide with
        return False


def resolve_run_id(variant: Mapping[str, Any], work_unit: str) -> tuple[str, list[str]]:
    """Pick a run id the kernel can actually start under. Retries bump the suffix.

    A variant's first attempt uses its declared run id. A RETRY needs a new one because the run
    directory AND the Beads session from the failed attempt still exist, and the kernel refuses
    both. The bump is recorded in the row, so a reader can see the run id that really ran.
    """
    base = variant["run_id"]
    notes = []
    for attempt in range(1, 50):
        candidate = base if attempt == 1 else f"{base}-r{attempt}"
        if (RUNS_DIR / candidate).exists() or _session_taken(candidate, work_unit):
            if attempt > 1:
                notes.append(f"{candidate} is taken")
            continue
        if attempt > 1:
            notes.append(f"retry ran as {candidate} (previous attempt's run dir/session is taken)")
        return candidate, notes
    raise RuntimeError(f"no free run id for {base} after 50 attempts")


def repeat_run_id(base_run_id: str, repeat_index: int) -> str:
    """The run id for repeat ``k``. Repeat 1 keeps the variant's declared id.

    Each repeat needs its own run directory AND its own Beads session: the kernel refuses to reuse
    either, so reusing the id would turn repeat 2 into a refused dispatch with no manifest.
    """
    return base_run_id if repeat_index <= 1 else f"{base_run_id}-rep{repeat_index}"


def archive_artefact(root: Path, variant: Mapping[str, Any], repeat_index: int) -> str | None:
    """Move the delivered artefact out of the boundary, keeping it as ``artefacts/rep<k>.md``.

    The next repeat must start from a boundary holding exactly the variant's file set (see the
    module docstring: the kernel excludes a unit's own output, and EMPTY would otherwise be a hard
    boundary_self_contaminated error). The bytes are preserved, never deleted.
    """
    source = Path(root) / variant["output_file"]
    if not source.is_file():
        return None
    target = Path(root) / variant["variant_dir"] / "artefacts" / f"rep{repeat_index}{source.suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.move(str(source), str(target))
    except OSError:
        return None
    return target.relative_to(root).as_posix()


def run_one(variant: Mapping[str, Any], *, root: Path, python: str | None = None,
            unit_timeout: int = 300, run_timeout: int = 3600, escalation_wait: int = 0,
            runner_cmd: Sequence[str] | None = None,
            repeat_index: int = 1, repeats_total: int = 1) -> tuple[dict[str, Any], str | None]:
    """Dispatch ONE run of a variant through the unmodified kernel. Returns (row, driver_error).

    ``escalation_wait=0`` parks an escalation immediately. Nobody is at the Guardian inbox for an
    unattended experiment, and the kernel's default of 1800s would spend half an hour per variant
    waiting for a human who is not there. The escalation itself is still recorded and still costs
    the variant its validity - it is a stop the worker chose, not a harness failure.
    """
    root = Path(root)
    python = python or sys.executable
    unit_manifest = json.loads((root / variant["manifest_path"]).read_text(encoding="utf-8"))
    work_unit = unit_manifest["units"][0]["work_unit"]
    declared = dict(variant)
    declared["run_id"] = repeat_run_id(str(variant["run_id"]), repeat_index)
    run_id, run_notes = resolve_run_id(declared, work_unit)
    effective = dict(declared)
    effective["run_id"] = run_id
    cmd = list(runner_cmd) if runner_cmd is not None else [python, str(KERNEL)]
    cmd += ["--manifest", str(root / variant["manifest_path"]), "--run-id", run_id,
            "--unit-timeout", str(unit_timeout), "--run-timeout", str(run_timeout),
            "--escalation-wait", str(escalation_wait)]
    suffix = "" if repeats_total <= 1 else f"-rep{repeat_index}"
    log_path = root / variant["variant_dir"] / f"runner{suffix}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    archived = None
    stale = RUNS_DIR / declared["run_id"]
    if stale.exists():
        # A retried run must not be refused by its own previous attempt: the kernel's durable
        # ledger refuses to reuse a run id it already has. The old attempt is ARCHIVED, never
        # deleted - it is evidence about a run that happened.
        archived = f"{declared['run_id']}.__prev-{int(time.time())}"
        try:
            stale.rename(RUNS_DIR / archived)
        except OSError as exc:
            return (collect_row(declared, exp_dir_rel=variant["variant_dir"], root=root,
                                duration_s=0.0, runner_exit=None,
                                driver_error=f"could not archive stale run dir: {exc}")[0], str(exc))
    started = time.time()
    error = None
    exit_code: int | None = None
    with log_path.open("w", encoding="utf-8") as handle:
        try:
            proc = subprocess.run(cmd, cwd=str(root), stdout=handle, stderr=subprocess.STDOUT,
                                  timeout=unit_timeout + 300, check=False)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            error = f"kernel timed out after {unit_timeout + 300}s"
        except OSError as exc:
            error = f"{type(exc).__name__}: {exc}"
    duration = time.time() - started
    row = collect_row(effective, exp_dir_rel=variant["variant_dir"], root=root,
                      duration_s=duration, runner_exit=exit_code, driver_error=error)
    row["command"] = " ".join(cmd[1:])
    row["runner_log"] = str(log_path.relative_to(root).as_posix()
                            if log_path.is_relative_to(root) else log_path)
    row["run_notes"] = run_notes
    row["repeat_index"] = repeat_index
    row["repeats_total"] = repeats_total
    row["artefact_archived_to"] = archive_artefact(root, variant, repeat_index)
    if archived:
        row["archived_previous_run_dir"] = archived
    return row, error



def result_path(root: Path, experiment_id: str, variant_id: str) -> Path:
    """The VARIANT summary: one file listing that variant's repeat rows."""
    return root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "results" / f"{variant_id}.json"


def repeat_result_path(root: Path, experiment_id: str, variant_id: str, repeat_index: int) -> Path:
    """One RUN's row. Per-run files are what make an interrupted repeat set resumable."""
    return (root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "results"
            / f"{variant_id}.rep{repeat_index}.json")


def variant_summary(rows: Sequence[Mapping[str, Any]], *, repeats_requested: int) -> dict[str, Any]:
    """The per-variant result file: its repeat rows plus the aggregate a reader checks first."""
    from _warehouse.tools.jev.counterfactual import labels as labels_mod  # noqa: PLC0415

    agg = labels_mod.aggregate(rows)
    tokens = [r.get("tokens_total") for r in rows if isinstance(r.get("tokens_total"), (int, float))]
    return {
        "variant_id": (rows[0].get("variant_id") if rows else None),
        "unit": (rows[0].get("unit") if rows else None),
        "files_included": list((rows[0].get("files_included") or []) if rows else []),
        "repeats_requested": repeats_requested, "repeats_completed": len(rows),
        "valid_count": sum(1 for r in rows if r.get("artefact_valid") is True),
        "spread": agg["spread"], "stability": agg["stability"],
        "outcome_classes": agg["classes"], "families": agg["families"],
        "tokens_mean": round(sum(tokens) / len(tokens)) if tokens else None,
        "repeats": [dict(r) for r in rows],
    }


def write_matrix(root: Path, experiment_id: str, record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Rebuild matrix.jsonl from the per-variant result files, in plan order, one row per RUN."""
    rows = []
    for variant in record["variants"]:
        path = result_path(root, experiment_id, variant["variant_id"])
        if not path.is_file():
            continue
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        # An older experiment wrote a bare row here; a repeats experiment writes a summary that
        # carries its rows. Both rebuild into the same flat matrix.
        if isinstance(loaded, dict) and isinstance(loaded.get("repeats"), list):
            rows.extend(loaded["repeats"])
        else:
            rows.append(loaded)
    matrix = root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "matrix.jsonl"
    with matrix.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return rows


def run_experiment(experiment_id: str, *, root: Path | None = None, unit_timeout: int = 300,
                   run_timeout: int = 3600, escalation_wait: int = 0,
                   python: str | None = None,
                   runner_cmd: Sequence[str] | None = None, retry_errors: bool = False,
                   only: Sequence[str] = (), limit: int | None = None,
                   repeats: int = 1) -> list[dict[str, Any]]:
    """Run every pending variant ``repeats`` times, sequentially. Resumable: a finished RUN is
    never re-run, so raising ``--repeats`` from 1 to 3 runs only the missing repeats."""
    root = Path(root or GENESIS_ROOT)
    repeats = max(1, int(repeats))
    record = variants_mod.load_experiment(experiment_id, root)
    ran = 0
    for variant in record["variants"]:
        if only and variant["variant_id"] not in only:
            continue
        if limit is not None and ran >= limit:
            print(f"STOP  limit {limit} variant(s) reached")
            break
        rows: list[dict[str, Any]] = []
        for repeat_index in range(1, repeats + 1):
            path = repeat_result_path(root, experiment_id, variant["variant_id"], repeat_index)
            if path.is_file() and not retry_errors:
                existing = json.loads(path.read_text(encoding="utf-8"))
                print(f"SKIP  {variant['variant_id']:<40} rep{repeat_index}/{repeats} already ran "
                      f"(outcome={existing.get('outcome')}, "
                      f"valid={existing.get('artefact_valid')})")
                rows.append(existing)
                continue
            print(f"RUN   {variant['variant_id']:<40} rep{repeat_index}/{repeats} "
                  f"{len(variant['files_included'])} file(s)", flush=True)
            row, _error = run_one(variant, root=root, python=python, unit_timeout=unit_timeout,
                                  run_timeout=run_timeout, escalation_wait=escalation_wait,
                                  runner_cmd=runner_cmd, repeat_index=repeat_index,
                                  repeats_total=repeats)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(row, indent=2), encoding="utf-8")
            print(f"      outcome={row.get('outcome')}  valid={row.get('artefact_valid')}  "
                  f"{row.get('duration_s')}s  tokens={row.get('tokens_total')}  "
                  f"run_id={row.get('run_id')}", flush=True)
            rows.append(row)
            write_matrix(root, experiment_id, record)
        ran += 1
        summary = variant_summary(rows, repeats_requested=repeats)
        result_path(root, experiment_id, variant["variant_id"]).write_text(
            json.dumps(summary, indent=2), encoding="utf-8")
        print(f"      {variant['variant_id']}: valid {summary['valid_count']}/{len(rows)}  "
              f"({summary['spread']})  stability={summary['stability']}", flush=True)
        write_matrix(root, experiment_id, record)
    written = write_matrix(root, experiment_id, record)
    print(f"matrix: {len(written)} row(s) (runs, not variants) -> "
          f"{(variants_mod.EXPERIMENT_ROOT_REL + '/' + experiment_id + '/matrix.jsonl')}")
    return written


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="run counterfactual evidence variants")
    ap.add_argument("--experiment", required=True)
    ap.add_argument("--repeats", type=int, default=1,
                    help="run each variant N times (own run id per repeat); a label needs more "
                         "than one observation of a nondeterministic worker")
    ap.add_argument("--unit-timeout", type=int, default=300)
    ap.add_argument("--run-timeout", type=int, default=3600)
    ap.add_argument("--escalation-wait", type=int, default=0,
                    help="seconds to wait for a Guardian answer before parking an escalation; "
                         "0 parks immediately, which is right for an unattended experiment")
    ap.add_argument("--retry-errors", action="store_true",
                    help="re-run repeats whose previous result was a driver/kernel failure "
                         "(re-runs every repeat when set: use --only to narrow it)")
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)
    run_experiment(args.experiment, unit_timeout=args.unit_timeout,
                   run_timeout=args.run_timeout, escalation_wait=args.escalation_wait,
                   retry_errors=args.retry_errors, only=args.only, limit=args.limit,
                   repeats=args.repeats)
    return 0



if __name__ == "__main__":
    raise SystemExit(main())
