# GAOT-1 durability layer

**Status:** v3, 2026-10-27. Verified **26/26** by the independent suite, **17/17** by the
red-first defect suite. **Not yet wired into GAOT-1** — see `WIRE_IN.md`.
**Date:** v1/v2 2026-08-18 (Guardian-approved); v3 closes the four ledger attacks proved in
`ADVERSARIAL_REVIEW_2026-10-27` §2.

```
python conformance_durability.py     # independent suite — exit 0 = the banked scope holds
python test_durability_defects.py    # red-first tests for the five 2026-10-27 defects
python durability.py                 # the module's own self-test (11 checks)
```

## What is banked and verified

| Capability | Verified by |
|---|---|
| Append-only ledger, **HMAC-SHA256 keyed**, fsync per write | clean chain verifies and is keyed; forgery rehashed from genesis rejected |
| Key lives outside the run directory | key inside the run dir refused (`key_inside_run_dir`) |
| Legacy (unkeyed) chains stay readable, and stay labelled | refused by default (`chain_unkeyed`); verifies only with `legacy_ok=True`, still reported `chain_unkeyed` |
| **Head anchored outside the ledger** | deleting `run/end` is caught by the anchor (`anchor_mismatch`) |
| Manifest binding required | `manifest_mismatch` / `manifest_unbound` on resume |
| Crash tolerance | a torn final write leaves earlier entries readable and reports the tear |
| **Quarantine-move rollback** | boundary restored AND every superseded byte survives in quarantine |
| **The safety guard** | `restore()` refuses an empty or `None` capture with `UnsafeRestore` |
| Capture limits **declared** | the receipt names the limits, the observed values and the breached limit |
| Resume, end to end | skips completed units, reports money saved, refuses changed/finished runs |
| Intent recorded before dispatch | a resumed run reports `interrupted_before_outcome` |
| No prohibited constructs | independent AST scan over `durability.py` **and** `anchor.py` |

## The five defects closed on 2026-10-27

| # | Was | Now |
|---|---|---|
| 1 | unkeyed chain: rewrite an outcome, recompute every hash → `verify_chain() == True` | `entry_hash = HMAC-SHA256(KEY, prev_hash ‖ body)`, `hmac.compare_digest`, key resolved from env or a path outside the run dir |
| 2 | delete `run/end` → finished run accepted `--resume` | `anchor.py`: `(seq, head_hash)` outside the run dir; resume requires length **and** head to match |
| 3 | `manifest_fingerprint` recorded at `run/start`, read by nothing | `RunLedger.manifest_fingerprint()` exposed; resume requires the binding |
| 4 | capture refused over limits, logged "UNAVAILABLE", nothing declared | `CaptureAttempt.to_receipt()` + `capture/limits` ledger entry: limits, observed, breached limit by name |
| 5 | resume re-ran a whole unit with no idea it had started | `unit/intent` written before dispatch; `interrupted_before_outcome` reported |

## The key, and what it is honestly worth

```bash
export GAOT_LEDGER_HMAC_KEY=$(python -c "import os;print(os.urandom(32).hex())")   # ≥32 bytes
# or: export GAOT_LEDGER_KEY_PATH=/somewhere/outside/the/repo/ledger.key
```

The key must live **outside the run directory**; a key beside the ledger is rewritten by the
same edit that forges it, so the module refuses it. `GAOT_LEDGER_LEGACY_OK=1` is the one
migration lever that lets a legacy chain verify without code changes, and it still reports
`chain_unkeyed`.

**A key on this host is a speed bump, not a seal** — the process that writes the ledger can
read the key. The Guardian's ruling (`root-of-trust-chain-plus-provider-2026-10-27`) demotes
HMAC for exactly that reason and makes the on-chain anchor the load-bearing witness.

## The anchor is a stub, and says so

`anchor.py` provides the `Anchor` interface, `LocalAnchor` (a file outside the run dir,
witness `local-only`, `on_chain=False`, labelled in every record) and `CanisterAnchor`, which
**raises `NotConfigured` on every call**. ICP is approved and not deployed; a stub that
returned a plausible hash would launder a local run into an externally attested one.

`anchor_absent` is a named finding, never a silent pass: an anchor that does not know the
run blocks resume with `anchor_absent`; supplying no anchor at all is declared as
`anchor_unchecked` in `ResumeVerdict.declarations`, which callers must surface.

## Resume is intent-recorded, not mid-unit resumable

`dur.intent(unit_id, details)` writes `unit/intent` **before** dispatch. A resumed run then
reports `interrupted_before_outcome` for units with an intent and no outcome, instead of
re-running them as though they had never started. **There is no checkpoint of a unit's
effects.** A unit cut off mid-write must be rolled back from quarantine or re-run
deliberately; the effect-sandwich rebuild is a separate unit of work.

## Provenance

`durability.py` v2 — drafted by `deepseek-v4-flash:cloud`, specified and adjudicated by the
orchestrator. v3 — the same model, 2026-10-27, against the five defects in the adversarial
review, red-first.
`conformance_durability.py` — orchestrator, independently of the implementer.
`anchor.py` — new in v3.

## Related

- `wayfinder/genesis-factory/evidence/ADVERSARIAL_REVIEW_2026-10-27.md` §2, §11 — the attacks
- `_warehouse/knowledge/conversation_graph/decisions/root-of-trust-chain-plus-provider-2026-10-27.md` — the ICP ruling
- `_warehouse/processes/no-deletion-principle.md` — the hard constraint this design serves
- `_warehouse/tools/gaot1_conformance/` — the same treatment applied to GAOT-1's own controls
