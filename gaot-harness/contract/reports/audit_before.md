# GAOT corpus audit — run contract v1.1.0

runs dir: `C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\gaot1\runs`  
contract: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\run_contract.json`  
verifier: `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness\contract\verify_run_v2.py`

## Coverage

- directories under `runs/`: 350
- analysed (manifest + ledger): **284**
- manifest but no ledger: 2
- ledger but no manifest: 41
- verifier crashes: 0

## Result

- complete under contract v1.1.0: **2 / 284**
- incomplete: 282

## Failure histogram (blocking artefacts)

| artefact | runs failing it |
|---|---|
| A7 | 247 |
| A8 | 247 |
| A11 | 247 |
| A12 | 247 |
| A5 | 245 |
| A10 | 245 |
| A1 | 33 |
| A2 | 27 |
| A4 | 4 |
| A6 | 4 |
| A9 | 4 |

## Failure histogram (codes)

| code | runs |
|---|---|
| timeout_missing | 247 |
| beads_receipt_missing | 245 |
| artifact_hash_missing | 244 |
| budget_status_not_passed | 243 |
| verifier_not_ok | 243 |
| verifier_missing_list_nonempty | 243 |
| receipts_too_few | 241 |
| artifact_bytes_mismatch | 240 |
| artifact_field_false | 240 |
| session_null | 238 |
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
| A5 | 244 |
| A1 | 33 |
| A4 | 4 |
| A7 | 1 |

## A2b — ledger omits units the manifest declares

- runs examined: 284
- units declared: 563, starts recorded: 538, outcomes recorded: 538
- declared units with no outcome in the hash chain: **25**
- runs with at least one such unit: **24 / 284**
- examples: codex-gaot1-smoke-20261022 (8 units, 7 outcomes); DRY-INTEGRATION-20260908 (8 units, 7 outcomes); DRY-RLM-VERIFY (8 units, 7 outcomes); DRY-RLM-VERIFY-2 (8 units, 7 outcomes); DRY-RLM-VERIFY-3 (8 units, 7 outcomes); DRY-RLM-VERIFY-4 (8 units, 7 outcomes); DRY20260818-130302 (8 units, 7 outcomes); DRY20260818-130706 (8 units, 7 outcomes)

## G9 — pass rule

- G9 PASS: 284, FAIL: 0, SKIP: 0
- `proceeded_when_it_should_have_stopped` total: 0 across 0 run(s)
- silent completions examined: 283
- units with no licence decision to judge (unevaluable): 281

