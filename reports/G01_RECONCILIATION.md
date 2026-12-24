# G-01 — `unit/intent` vocabulary reconciliation

**Date:** 2026-12-07 · **Tree:** `/home/hermes/gaot-verify/gaot-harness/contract` (not a git repo; no commit made)
**Verdict:** the harness now declares and checks the kind the kernel emits. Targeted test: RED before, GREEN after. Full contract suite 52/52.
**Not claimed:** G-01 as a whole is not closed. Five more kernel kinds remain undeclared, and the ledger *key* format diverges (§6).

---

## 1. The emission

| | |
|---|---|
| Writer | `_warehouse/tools/gaot1_durability/durability.py:1539` — `DurableRun.intent()` |
| Called from | `_warehouse/tools/gaot1/runner.py:2255` — `dur.intent(wu, {boundary, output_file, role})`, immediately before `dur.before_unit(wu)` (`:2258`) |
| Payload | `{"unit_id": <WU>, "recorded_at": <iso>, "details": {boundary, output_file, role}}` |
| Meaning | pre-dispatch record: the unit is *about to be attempted*. It is not a start and not an outcome. |
| Kernel unchanged | `sha256(gaot1/runner.py)` = `0a5d4a7a…6c64585a`, equal to `KERNEL_PINS.json` |

## 2. The defect (before)

`grep -c unit/intent run_contract.json` → **0**. Contract 1.2.0 declared five kinds, the kernel writes a sixth, so `ledger_kind_allowed()` rejected every dispatched run:

```
contract 1.2.0 + unit/intent present
  exit=1 complete=False failed=['A2']
  A2 FAIL codes=['ledger_kind_unknown']   detail: line 2: kind='unit/intent'
```

## 3. The change

**`run_contract.json` → 1.3.0** (`+24 / −2` lines)
- `ledger_kinds`: `run/start, unit/intent, unit/start, unit/outcome, unit/classified, run/end`
- A2 `codes` gains `intent_payload_invalid`, `intent_unknown_unit`; A2 `byte_check` now spells the six-kind set and says an intent carries no coverage weight
- new sub-check **A2d** `ledger_unit_intent_entries`: payload must carry `unit_id` as a non-empty string, must name a manifest-declared unit; `details` free text not validated; skipped when the manifest is unreadable (A1 owns that)
- `version_notes` entry for 1.3.0 (change + why + dated), 1.1.2/1.2.0 still supported

**`verify_run_v2.py`** (`+60 / −1` lines)
- `SUPPORTED_CONTRACT_VERSIONS = ("1.1.2", "1.2.0", "1.3.0")`
- `INTENT_KIND` + `_check_intent_entries()` (A2d), wired into the A2 detail line
- deliberately **not** added to `UNIT_LEDGER_KINDS`: an intent must not satisfy A2b, so a unit recorded only as an intent still fails `ledger_missing_unit_outcomes`

**`tests/test_verify_run_v2.py`** (`+37 / −0` lines) — `UnitIntentVocabularyTest`, 3 cases:
inserts the kernel-shaped entry at seq 2 and re-chains (so only the vocabulary can fail): accepted · intent naming an undeclared unit fails `intent_unknown_unit` · an undeclared kind still fails `ledger_kind_unknown`.

### Before / after bytes

| file | before B | before sha256 | after B | after sha256 |
|---|---|---|---|---|
| `run_contract.json` | 37 488 | `c4a14c9b…49e7e48` | 40 882 | `68c70fd4…2d019b` |
| `verify_run_v2.py` | 119 514 | `6d5ea274…b8b2cb1` | 122 562 | `889310dc…7e82be` |
| `tests/test_verify_run_v2.py` | 29 368 | `f7548adf…4b2367` | 31 290 | `283967f5…787140` |

Backups: `/home/hermes/backup/{run_contract.json,verify_run_v2.py,test_verify_run_v2.py}.g01-before`.

## 4. Proof

**Targeted test — RED before the change** (`python3 -m unittest tests.test_verify_run_v2.UnitIntentVocabularyTest`):
```
FAIL test_unit_intent_is_accepted           AssertionError: 1 != 0 ; "ledger_kind_unknown"
FAIL test_unit_intent_still_names_a_declared_unit  expected intent_unknown_unit, got ledger_kind_unknown
Ran 3 tests — FAILED (failures=2)
```

**GREEN after:**
```
test_an_undeclared_kind_is_still_rejected ... ok
test_unit_intent_is_accepted              ... ok
test_unit_intent_still_names_a_declared_unit ... ok
Ran 3 tests — OK
```
**Full contract suite:** 49/49 before → **52/52 after** (`tests/test_verify_run_v2.py` + `tests/test_fail_opens.py`).
**Harness vocabulary test** (`gaot-harness/tests/test_jev_switch.py`): 24/25 pass, incl. `test_a2_prose_lists_the_same_vocabulary_the_contract_declares` (A2 prose ≡ `ledger_kinds`) and `test_the_declaring_contract_version_is_supported_by_the_verifier`. The 25th errors on `ModuleNotFoundError: fastapi` — an environment gap, unrelated to this change.

**Same run, two contracts** (`/home/hermes/g01_demo.py`, one fixture carrying the kernel's entry):
```
BEFORE contract 1.2.0, intent  : exit=1 complete=False failed=['A2'] A2 FAIL ['ledger_kind_unknown']
BEFORE contract 1.2.0, control : exit=0 complete=True  failed=[]     A2 PASS
AFTER  contract 1.3.0, intent  : exit=0 complete=True  failed=[]     A2 PASS ; A2d: 1 intent entry for declared units, not counted as coverage
AFTER  contract 1.3.0, control : exit=0 complete=True  failed=[]     A2 PASS ; A2d: no intent entries
```
Verifier report carries the new contract identity: `contract_integrity = {ok: true, version: "1.3.0", sha256: 68c70fd4…, supported_versions: [1.1.2, 1.2.0, 1.3.0]}`.

Raw evidence: `/home/hermes/g01_proof_evidence.txt`, `/home/hermes/g01_red.log`, `/home/hermes/g01_green.log`, `/home/hermes/g01_suite.log`.

### Host repair needed to run the suite at all
`GAOT-PRD-EXEC-20260909-R1` captured `docs/build_history/ARIA-COM_CRB_SESSION_PROMPT_2026-07-25.md` from the laptop; it was absent on the VPS, so A4 failed before any change (49-test baseline was red). Restored the file to `/home/hermes/gaot-verify/docs/build_history/`, sha256 `b436f16c…1f41cb0b` — equal to the hash recorded in the run's own evidence. Additive only; no run artefact rewritten.

## 5. Files changed

| file | change |
|---|---|
| `gaot-harness/contract/run_contract.json` | 1.2.0 → 1.3.0, kind + A2d + codes + prose + version note |
| `gaot-harness/contract/verify_run_v2.py` | version tuple, `INTENT_KIND`, `_check_intent_entries` |
| `gaot-harness/contract/tests/test_verify_run_v2.py` | `UnitIntentVocabularyTest` (3 tests) |
| `gaot-verify/docs/build_history/ARIA-COM_…md` | restored (host repair, hash-verified) |

## 6. What remains (not done here)

The kernel writes 9 kinds; the contract now declares 6. Still undeclared — so a run carrying any of them still fails `ledger_kind_unknown`:

`unit/skipped` (durability.py:1544) · `unit/interrupted` (:1578) · `capture/limits` (:1604) · `rollback/unavailable` (:1625) · `rollback/performed` (:1631)

Second, separate divergence: current kernel ledgers carry `key_id` and `scheme` on each line, and A2's six-key rule rejects them — the measured A2 finding on a real 2026-12-06 run is now `ledger_keys_invalid` (`extra=['key_id','scheme']`), not the vocabulary. That is a ledger-format decision, not a kind addition, and was left out of the G-01 vocabulary unit deliberately.
