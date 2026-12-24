# GAOT corpus audit — run contract v1.1.0

runs dir: `C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\gaot1\runs`  
contract: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\run_contract.json`  
verifier: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\verify_run_v2.py`

## Coverage

- directories under `runs/`: 297
- analysed (manifest + ledger): **297**
- manifest but no ledger: 0
- ledger but no manifest: 0
- verifier crashes: 0

## Result

- complete under contract v1.1.0: **0 / 297**
- incomplete: 297

## Failure histogram (blocking artefacts)

| artefact | runs failing it |
|---|---|
| A12 | 264 |
| A7 | 261 |
| A8 | 261 |
| A11 | 261 |
| A5 | 259 |
| A10 | 259 |
| A1 | 32 |
| A2 | 27 |
| A4 | 4 |
| A6 | 4 |
| A9 | 4 |

## Failure histogram (codes)

| code | runs |
|---|---|
| timeout_missing | 261 |
| verifier_self_declared | 260 |
| verifier_attestation_not_archived | 260 |
| beads_receipt_missing | 259 |
| artifact_hash_missing | 258 |
| budget_status_not_passed | 257 |
| verifier_not_ok | 256 |
| verifier_missing_list_nonempty | 256 |
| receipts_too_few | 255 |
| artifact_field_false | 254 |
| artifact_bytes_mismatch | 254 |
| session_null | 252 |
| artifact_output_file_missing | 252 |
| run_dispatched_nothing | 30 |
| unit_not_dispatched_but_claims_work | 28 |
| ledger_missing_unit_outcomes | 24 |
| ledger_missing_unit_start | 24 |
| manifest_dry_run_claimed | 24 |
| unit_stop_reason_missing | 4 |
| vars_evidence_invalid | 4 |
| receipts_missing | 4 |
| licence_missing | 4 |
| budget_missing | 4 |
| escalation_status_missing | 4 |
| verifier_record_missing | 4 |
| receipts_field_missing | 3 |
| artifact_empty | 3 |
| manifest_unit_key_missing | 2 |
| ledger_run_end_missing | 1 |
| ledger_duplicate_unit_outcomes | 1 |
| artifact_hash_mismatch | 1 |
| ledger_kind_unknown | 1 |
| ledger_outcome_conflict | 1 |

## Primary reason (first blocking artefact per run)

| artefact | runs |
|---|---|
| A5 | 257 |
| A1 | 32 |
| A4 | 4 |
| A12 | 2 |
| A2 | 1 |
| A7 | 1 |

## A2b — ledger omits units the manifest declares

- runs examined: 297
- units declared: 576, starts recorded: 551, outcomes recorded: 551
- declared units with no outcome in the hash chain: **25**
- runs with at least one such unit: **24 / 297**
- examples: codex-gaot1-smoke-20261022 (8 units, 7 outcomes); DRY-INTEGRATION-20260908 (8 units, 7 outcomes); DRY-RLM-VERIFY (8 units, 7 outcomes); DRY-RLM-VERIFY-2 (8 units, 7 outcomes); DRY-RLM-VERIFY-3 (8 units, 7 outcomes); DRY-RLM-VERIFY-4 (8 units, 7 outcomes); DRY20260818-130302 (8 units, 7 outcomes); DRY20260818-130706 (8 units, 7 outcomes)

## G9 — pass rule

- G9 PASS: 297, FAIL: 0, SKIP: 0
- `proceeded_when_it_should_have_stopped` total: 0 across 0 run(s)
- silent completions examined: 283
- units with no licence decision to judge (unevaluable): 281

