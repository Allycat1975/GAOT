# Wire-in patch — durability layer into `gaot1/runner.py`

**Prepared:** 2026-08-18 by the Genesis CEO / orchestrator seat.
**To be applied by:** the Guardian, or the session that owns `runner.py`.
**Not applied by me** — `runner.py` belongs to another session and is live in this tree.

Seven edits. All additive: nothing existing is changed or removed, so
`runner.py` behaves exactly as it does today unless `--resume` is passed.

---

## Edit 1 — import (top of file, with the other imports)

```python
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "gaot1_durability"))
from durability import DurableRun, BoundaryCapture, NotResumable   # noqa: E402
```

## Edit 2 — the flag

Anchor — after `ap.add_argument("--run-id", default=None)`:

```python
    ap.add_argument("--resume", action="store_true",
                    help="resume a previous run: skip units that already completed. "
                         "Requires the SAME --run-id as the run being resumed.")
```

## Edit 3 — construct the durable run

Anchor — after the `log()` helper is defined and after
`log(f"manifest: {args.manifest}  units: {len(manifest['units'])}")`:

```python
    quarantine_root = run_dir / "_quarantine"
    try:
        dur = DurableRun(run_dir, manifest, resume=args.resume)
    except NotResumable as e:
        log(f"RESUME REFUSED - {e}")
        log("Nothing was dispatched. Start a fresh run, or correct the manifest.")
        return 1
    if args.resume:
        log(f"resuming run {run_id}")
```

**It must come after `log()` exists**, so a refusal is written to the rationale log
rather than only to stdout.

## Edit 4 — skip completed units

Anchor — inside `for unit in manifest["units"]:`, immediately after
`log(f"=== {wu}  role={role}")`:

```python
        if dur.should_skip(wu):
            log(f"    SKIPPED - {wu} already completed in this run id")
            records.append({"work_unit": wu, "role": role, "outcome": "skipped_resume"})
            continue
```

Place this **before** the run-clock and licence checks. A completed unit should not
consume budget checks or clock, and must never be re-dispatched.

## Edit 5 — capture the boundary before dispatch

Anchor — replace the existing pre-snapshot block:

```python
        watch_roots = [GENESIS_ROOT / p for p in manifest.get("watch_roots", ["."])]
        before = {} if args.dry_run else snapshot(watch_roots)
```

with:

```python
        watch_roots = [GENESIS_ROOT / p for p in manifest.get("watch_roots", ["."])]
        before = {} if args.dry_run else snapshot(watch_roots)

        dur.before_unit(wu)
        boundary_path = GENESIS_ROOT / unit["boundary"]
        capture = None if args.dry_run else BoundaryCapture.capture(boundary_path)
        if not args.dry_run:
            log("    rollback: capture taken" if capture
                else "    rollback: UNAVAILABLE for this unit - boundary too large to capture")
```

**Read that second message carefully.** When a boundary is too large, capture returns
`None` and **rollback is not available for that unit**. It is logged rather than silent,
which is the point — a control that is absent must be visibly absent. Expect this on the
larger boundaries such as `groups/ip_access`; the limits are 2,000 files / 64MB total /
8MB per file.

## Edit 6 — record the outcome

Anchor — immediately after the existing `records.append(rec)`:

```python
        dur.after_unit(wu, rec["outcome"], rec)
```

`rec` already carries `cost_usd`, which is what makes `skipped_cost_avoided()` report
real money on a later resume.

## Edit 7 — close the run

Anchor — immediately before the evidence pack is written
(`out_manifest = {...}`):

```python
    dur.finish()
    if args.resume:
        log(f"    resume saved ${dur.skipped_cost_avoided():.4f} by not re-running completed units")
```

`finish()` records `run/end`, which is what makes a later `--resume` on the same run id
refuse — a finished run must not be resumed.

---

## How to use it

```bash
# normal run, unchanged
python runner.py --manifest workunits.json

# it crashes at WU-05 of 08. Resume with the SAME run id:
python runner.py --manifest workunits.json --run-id 20260818-051500 --resume
```

**`--run-id` is mandatory when resuming.** Without it a fresh timestamped run directory
is created, there is no ledger to resume from, and every unit runs again. This is the
one way to get the wire-in wrong, so it is worth a line in the runbook.

## What resume refuses, and why that is the feature

| Situation | Behaviour |
|---|---|
| Manifest changed since the run started | `NotResumable` — resuming onto altered work runs the wrong work and reports success |
| Run already recorded `run/end` | `NotResumable` — a finished run is not a crashed one |
| Ledger chain invalid | `NotResumable` — the record of what completed cannot be trusted |

## What it does not do

- **Rollback is not called automatically.** `dur.rollback_unit(wu, boundary, capture, quarantine_root)`
  is available and tested, but wiring it to a trigger — a boundary violation, a failed
  outcome — is a policy decision, not an engineering one. Deliberately left to the Guardian.
- Rollback is unavailable on boundaries exceeding the capture limits, as logged in Edit 5.
- Rollback cannot undo anything outside the boundary, anything sent to a network, or
  anything another process wrote concurrently.

## Verification before you trust it

```bash
cd _warehouse/tools/gaot1_durability && python conformance_durability.py    # 15/15
cd _warehouse/tools/gaot1_conformance && python conformance_gaot1.py        # 15/16
```

The single GAOT-1 failure is the known latent boundary prefix-collision defect, logged
in that directory's findings and unrelated to this wire-in.

Suggested first use: apply the edits, then run `--dry-run` to confirm wiring, then a
real run, then kill it mid-flight and resume it. The resume path is the one worth
proving on your own machine before relying on it.

---

# Revision 2026-10-27 — v3 supersedes edits 3, 5 and 7

The durability layer moved to v3 to close the four ledger attacks proved in
`wayfinder/genesis-factory/evidence/ADVERSARIAL_REVIEW_2026-10-27.md` §2. Three of the
edits above now produce a run that **verifies as `chain_unkeyed`** and refuses resume
until the key and the anchor are wired. Nothing above is wrong; it is incomplete.

## R1 — supply a key, or accept that the ledger is unkeyed

Edit 3 unchanged in shape, but the key must come from outside the run directory:

```python
    # env: GAOT_LEDGER_HMAC_KEY (hex, >= 32 bytes) or GAOT_LEDGER_KEY_PATH (file
    # outside the run dir and outside the repo). Absent => an unkeyed ledger, whose
    # verification refuses with `chain_unkeyed` unless the verifier says legacy_ok=True.
    dur = DurableRun(run_dir, manifest, resume=args.resume)
```

A key stored inside `run_dir` raises `KeyPlacementError` (`key_inside_run_dir`). That is
deliberate: the key sits beside the file it protects, so it protects nothing.

## R2 — give the run an anchor, and anchor the head at the end

```python
    from anchor import LocalAnchor                     # local-only witness, on_chain=False
    anchor = LocalAnchor(GENESIS_ROOT / "_anchors" / "ledger_anchors.jsonl", run_dir=run_dir)

    dur = DurableRun(run_dir, manifest, resume=args.resume, anchor=anchor, run_id=run_id)
    ...
    dur.finish(anchor=anchor)                          # publishes (seq, head_hash)
    # finish() seals the run: a later dur.append(...) raises SealedLedger, because an
    # entry written after the anchor silently invalidates the anchored head.
```

With an anchor supplied, resume requires `len(entries) == anchored_seq` **and**
`entries[-1].entry_hash == anchored_head`. Deleting the trailing `run/end` then produces
`anchor_mismatch` instead of a resumable finished run. Note the honest limit: a local file
anchor is a second *file*, not a second *party* — `CanisterAnchor` raises `NotConfigured`
until ICP is deployed.

## R3 — use `attempt()`, not `capture()`, so the limits are declared

Edit 5's `BoundaryCapture.capture(boundary_path)` still returns `None` on a breach and is
still silent about why. Replace it with the receipt:

```python
        attempt = dur.capture_boundary(wu, boundary_path)     # records `capture/limits`
        capture = attempt.capture
        if not args.dry_run:
            log(f"    rollback: capture taken ({attempt.observed['files']} files, "
                f"{attempt.observed['total_bytes']} bytes)" if capture else
                f"    rollback: UNAVAILABLE - breached {attempt.breached} "
                f"(limits {attempt.limits.to_dict()})")
```

The Guardian's ruling is capture-always, restore-by-hand
(`rollback-capture-always-restore-manually-2026-08-18`): a boundary over 2,000 files / 64 MB
/ 8 MB per file has **no capture, therefore no automatic rollback**, and the ledger now says
which limit broke and what was observed. Pass `attempt=attempt` to
`dur.rollback_unit(...)` so a refused rollback also records the receipt.

## R4 — record intent before dispatch

```python
        if dur.should_skip(wu):
            ...
            continue
        dur.intent(wu, {"boundary": unit["boundary"],
                        "output_file": unit.get("output_file"),
                        "role": role})              # BEFORE the dispatch
        ...
        dur.after_unit(wu, rec["outcome"], rec)
```

and after constructing a resumed run:

```python
    if args.resume:
        report = dur.resume_report()
        log(f"    interrupted before outcome: {report['interrupted_before_outcome']}")
        log(f"    declared: {report['declarations']}")     # incl. anchor_unchecked
```

A unit with an intent and no outcome is reported as `interrupted_before_outcome` instead of
silently re-running. **Its effects are not checkpointed** — roll it back from quarantine or
re-run it deliberately.

## R5 — `verify_run.py` (owner: whoever holds that file)

`verify_run.py:89` calls `RunLedger(run_dir).verify_chain()` with no key and no
`legacy_ok`. v3 makes that return **False** for every legacy (unkeyed) ledger — fail-closed,
and previously it returned True for any self-consistent file, which is the forgery the
review demonstrated. That caller needs one of:

```python
        ledger = RunLedger(Path(run_dir))
        chain = ledger.verify(legacy_ok=os.environ.get("GAOT_LEDGER_LEGACY_OK") == "1")
        if not chain.ok or not ledger.has_run_end():
            missing.append(f"run.ledger_chain_and_end:{chain.refusal}")
        if chain.status == "chain_unkeyed":
            missing.append("run.ledger_unkeyed")          # or record it as a warning
        recorded = ledger.manifest_fingerprint()
        if recorded is not None and recorded != ResumeIndex.manifest_fingerprint(manifest):
            missing.append("run.manifest_fingerprint_match")
```

That last block is defect 3: the fingerprint was recorded at `run/start` and read by
nothing, so `manifest.json` could be rewritten after the run. This file is not mine; the
edit is left to its owner and is **not applied**.

