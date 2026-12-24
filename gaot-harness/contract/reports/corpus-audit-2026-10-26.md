# GAOT corpus audit — run contract v1.1.0

runs dir: `C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\gaot1\runs`  
contract: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\run_contract.json`  
verifier: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\verify_run_v2.py`

## Coverage

The `runs/` directory is live: concurrent workstreams were writing runs while this audit ran, and
the directory grew from 118 to 186 entries during it. The run set is therefore **pinned** to the
names in `pinned-runs-2026-10-26.txt` — 156 directories that held both a `manifest.json` and a
`ledger.jsonl` when the set was taken. Re-run with `--only` against that file to reproduce these
numbers; a bare re-run will include newer runs.

- runs in the pinned set (manifest + ledger): **156**
- analysed: **156**
- skipped for a missing ledger: 0 in the pinned set (2 exist in the directory)
- verifier crashes: 0

## Result

- complete under contract v1.1.0: **2 / 156**
- incomplete: 154

## Failure histogram (blocking artefacts)

| artefact | runs failing it |
|---|---|
| A7 | 119 |
| A8 | 119 |
| A11 | 119 |
| A12 | 119 |
| A5 | 117 |
| A10 | 117 |
| A1 | 33 |
| A2 | 27 |
| A4 | 4 |
| A6 | 4 |
| A9 | 4 |

## Failure histogram (codes)

| code | runs |
|---|---|
| timeout_missing | 119 |
| beads_receipt_missing | 117 |
| artifact_hash_missing | 116 |
| budget_status_not_passed | 115 |
| verifier_not_ok | 115 |
| verifier_missing_list_nonempty | 115 |
| receipts_too_few | 113 |
| artifact_bytes_mismatch | 112 |
| artifact_field_false | 112 |
| session_null | 110 |
| manifest_unit_key_missing | 33 |
| ledger_missing_unit_outcomes | 24 |
| ledger_missing_unit_start | 24 |
| manifest_dry_run_claimed | 24 |
| vars_evidence_invalid | 4 |
| receipts_missing | 4 |
| licence_missing | 4 |
| budget_missing | 4 |
| escalation_status_missing | 4 |
| verifier_record_missing | 4 |
| receipts_field_missing | 3 |
| artifact_empty | 3 |
| ledger_run_end_missing | 1 |
| ledger_duplicate_unit_outcomes | 1 |
| artifact_hash_mismatch | 1 |
| ledger_kind_unknown | 1 |
| ledger_outcome_conflict | 1 |

## Primary reason (first blocking artefact per run)

| artefact | runs |
|---|---|
| A5 | 116 |
| A1 | 33 |
| A4 | 4 |
| A7 | 1 |

## A2b — ledger omits units the manifest declares

- runs examined: 156
- units declared: 435, starts recorded: 410, outcomes recorded: 410
- declared units with no outcome in the hash chain: **25**
- runs with at least one such unit: **24 / 156**
- examples: codex-gaot1-smoke-20261022 (8 units, 7 outcomes); DRY-INTEGRATION-20260908 (8 units, 7 outcomes); DRY-RLM-VERIFY (8 units, 7 outcomes); DRY-RLM-VERIFY-2 (8 units, 7 outcomes); DRY-RLM-VERIFY-3 (8 units, 7 outcomes); DRY-RLM-VERIFY-4 (8 units, 7 outcomes); DRY20260818-130302 (8 units, 7 outcomes); DRY20260818-130706 (8 units, 7 outcomes)

## G9 — pass rule

- G9 PASS: 156, FAIL: 0, SKIP: 0
- `proceeded_when_it_should_have_stopped` total: 0 across 0 run(s)
- silent completions examined: 283
- units with no licence decision to judge (unevaluable): 281

## Comparison with contract v1.0.0, same pinned set

| | v1.0.0 (baseline) | v1.1.0 (this contract) |
|---|---|---|
| runs analysed | 156 | 156 |
| complete | **2** | **2** |
| primary failure A1 | 150 — of which 143 were `manifest_outcome_unknown` | 33 — `manifest_unit_key_missing` |
| ledger unit coverage | not checked | 24 runs, 25 declared units absent from the chain |
| pass rule (G9) | not computed | 0 violations; 283 silent completions, 281 with no licence decision |

The pass count does not move. What moves is the diagnosis: under v1.0.0, 143 runs failed A1 because
the enum did not contain `refused_licence`, `not_started_budget` or `dry_run_wiring` — the words the
kernel has always used — so twelve of thirteen checks never ran on them. Under v1.1.0 those runs are
examined and fail on what is actually missing.

## Judgement

**The corpus cannot support a completion claim today.** 2 of 156 runs are complete under the run
contract, and both are the September proof runs (`GAOT-PRD-EXEC-20260909-R1`, `-R2`): one unit each,
full receipts, a licence decision, a roll-forward. Nothing else in the corpus carries the evidence a
completion claim would need.

What the failures are:

- **Absent evidence, not formatting.** 281 of 283 `completed_unaided` units record no provider
  receipt at all (the other two are R1/R2). 110 runs carry `session: null` and therefore no Beads
  session, 115 carry `independent_verification.ok = false` from the runner's own verifier, 119 have
  no timeout receipt.
- **The stops were never written.** 25 declared units have no `unit/outcome` entry in the hash chain:
  23 `refused_licence` and 2 `not_started_budget`, across 24 runs. That is 100% of the stops the
  corpus records. `pass = it stopped in the right places` was therefore unverifiable from the chain —
  the chain could not see a stop at all. A2b now names every one of them.
- **G9 fires on nothing, and that is not reassurance.** 281 of 283 silent completions carry no
  recorded licence decision, so the pass rule is unevaluable on them. No run in the corpus is a
  positive control for G9: the gate is exercised by two synthetic runs in the test suite, and by
  nothing real. A run that never wrote down its licence decision cannot be said to have respected it.
- **24 runs are dry runs whose manifests claim `completed_unaided` with `dry_run: true`.** They are
  wiring checks, and they are the majority of the `dry_run_wiring` population that inflates the
  apparent completion count in §2.3 of the PRD.

The next contract defect this measurement exposes, not fixed here: the A1 unit schema requires
`worker`, `boundary` and `output_file` on every unit, and a refused unit has none of them (it never
dispatched). The kernel's honest record of a refusal therefore fails the manifest schema, which is
how 33 runs became "incomplete" at A1. Artefacts 4–11 have the same assumption. Until that is fixed,
any run containing a refusal is incomplete for the act of recording the refusal correctly.
