# Counterfactual ground truth for evidence selection

The 83 shadow records have no answer key, so no evidence classifier can be scored against them.
This harness DEFINES the answer key by experiment:

> a file MATTERS if the stage produces a contract-valid artefact WITH it and FAILS WITHOUT it.

## How the kernel stays untouched

`_warehouse/tools/gaot1/runner.py` is read-only. Each variant is a manifest whose unit dict is
**byte-identical to the planner's unit except `boundary` and `output_file`**:

* `boundary` points at a materialised copy of the unit's input directory holding exactly the
  chosen subset (kernel evidence collection is `boundary.rglob`);
* `output_file` is the same relative path inside that copy, because `write_artifact` refuses to
  write outside the boundary.

Nothing else moves - task, role, avatar, worker, `definition_of_done`, required headings.
`tests/test_counterfactual.py` asserts the diff is exactly those two keys, on real manifests too.

The copy lives under `FOREST/ip_pipeline/runs/_cf/<experiment>/<variant_id>/boundary/` because
`routing_registry.route_path` derives the OWNER from the boundary path: a copy under `_warehouse/`
resolves to `ceo_genesis_holdings` and every variant becomes a `control_mismatch` against
`expected_owner`. `variants.assert_route_preserved` refuses to write a variant whose route differs.

## The four pieces

| module | job |
|---|---|
| `variants.py` | plan + materialise FULL, NAMED sets (e.g. MINIMAL), leave-one-out (`--loo-files` to narrow), add-one (cap 4), SINGLE (top 3 by JEV rank), EMPTY |
| `driver.py` | run each variant through the unmodified kernel by subprocess, sequentially, RESUMABLE, `--repeats N` with its own run id per repeat |
| `labels.py` | matrix -> NECESSARY_FOR_VALIDITY / NECESSARY_FOR_COMPLETION / IRRELEVANT / HARMFUL / UNKNOWN / UNSTABLE per file, majority over repeats with the spread kept |
| `score.py` | score `evidence.py`'s rule scorer (p@1,3,5, recall, Spearman) and the planner incumbent |

`artefact_valid` comes from `verify_run.verify_manifest` - the repo's independent verifier, the
same function the kernel calls at the end of a run - restricted to this unit's checks, AND the
kernel's own `completed_unaided` outcome AND a hash match on the delivered file.
`verify_run_v2.py` / `run_contract.json` do not exist in this repo; `verify_run.py` is the only
contract module present and its sha256 is recorded on every row.

A variant that cannot run is RECORDED (`outcome=driver_error|no_manifest|driver_timeout`,
`artefact_valid=null`, `failure_kind` set), never dropped, and becomes UNKNOWN - a failure to run
is not evidence of unimportance.

## Usage

```bash
cd <repo>
python -m _warehouse.tools.jev.counterfactual.variants \
  --manifest FOREST/ip_pipeline/manifest_forest_ip_pipeline.json --unit U1 \
  --experiment forest-u1-20261027 \
  --planner-set 99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md 99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md \
                99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md 99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md
python -m _warehouse.tools.jev.counterfactual.driver   --experiment forest-u1-20261027 --unit-timeout 300 --repeats 3
python -m _warehouse.tools.jev.counterfactual.labels   --experiment forest-u1-20261027
python -m _warehouse.tools.jev.counterfactual.score    --experiment forest-u1-20261027
python _warehouse/tools/jev/counterfactual/tests/test_counterfactual.py   # 31 tests, no network
```

Build only what a decisive question needs: `--named-set ID=a.md,b.md` adds an explicitly declared
set (that is how MINIMAL is built), `--loo-files` narrows leave-one-out to named files,
`--add-cap 0` / `--no-single` drop those families.

Outputs, all under `FOREST/ip_pipeline/runs/_cf/<experiment>/`: `variants.json`, `matrix.jsonl`,
`labels.json`, `score.json`, `results/<variant>.rep<k>.json` (one per RUN) and
`results/<variant>.json` (that variant's repeat summary), and per variant
`<variant>/variant_manifest.json`, `<variant>/runner-rep<k>.log`, `<variant>/artefacts/rep<k>.md`
(the delivered artefact of each repeat) and `<variant>/boundary/` (the evidence copy, left holding
exactly the variant's file set between repeats).

Driver flags that matter: `--repeats N`, `--escalation-wait 0` (an unattended experiment has no
Guardian to answer, and the kernel default of 1800s would park each escalating variant for half an
hour), `--retry-errors`, `--only`, `--limit`. A retry bumps the run id (`-r2`, `-r3`, ...) because
the kernel refuses a run directory or Beads session left by the failed attempt; the previous
attempt's run dir is archived as `<run_id>.__prev-<ts>`, never deleted.

## Two facts, not one label, and never one run

**One run cannot carry a label.** The worker is a nondeterministic LLM; the first U1 experiment
labelled 11 files from 13 single runs each. `--repeats N` gives every repeat its own run id
(`<run_id>`, `<run_id>-rep2`, ...) and its own row, and `labels.py` aggregates by MAJORITY while
reporting the spread. A contrast whose repeats disagree is labelled `UNSTABLE` - the flip is the
finding, not something a majority vote may smooth away. Stability is per contrast:
`STABLE` / `UNSTABLE` / `INCOMPLETE` (some repeats gave no verdict, the rest agreed) / `NO_VERDICT`.

**One label conflated two facts.** `NECESSARY` said "FULL is valid and FULL-minus-this-file is not
valid", but GAOT's pass rule counts a worker stopping in the right place as CORRECT behaviour. So
the removal can fail in two different ways:

| label | the fact that produced it | `outcome_class` |
|---|---|---|
| `NECESSARY_FOR_VALIDITY` | removal COMPLETED but the artefact failed the contract | `invalid_artefact` |
| `NECESSARY_FOR_COMPLETION` | removal produced NO completed artefact (escalation/halt) | `escalated` / `halted` |
| `IRRELEVANT` | removal still produced a valid artefact | `valid_completion` |
| `HARMFUL` | adding it to a valid FULL produced no valid artefact | `invalid_artefact` / `halted` |
| `UNKNOWN` | errored, never run, or no valid baseline | `errored` / `not_run` |
| `UNSTABLE` | the repeats disagreed | `mixed` |

Every file record carries `outcome_class`, so a reader sees which fact produced the label instead of
inferring it from the name; `blocked_by` says whether a `UNSTABLE` came from the contrast or from a
flapping baseline. `NECESSARY` survives only as `counts["NECESSARY (union)"]` /
`derived_views["NECESSARY (union)"]`, explicitly a DERIVED UNION and not a label: a
`__FOR_COMPLETION` file can be dropped without making a delivered artefact worse, a
`__FOR_VALIDITY` file cannot.


## One real unit: FOREST U1 (`forest-u1-20261027`)

`deepseek-v4.1-flash` via the existing `hermes_rlm` path, local Ollama, 13 variants, 249s total
(mean 19.1s, median 18.3s, min 3.6s EMPTY, max 43.6s ADD-WORKFLOW_REPORT), 75,005 tokens.

```
variant                        files  verdict  outcome                  cite_in cite_out   tok     s
FULL                               4  VALID    completed_unaided             4        0   5741   4.9
EMPTY                              0  INVALID  invalid_output_contract       -        -   3079   3.6
LOO-01 00_NEW_PROJECT_IDEAS        3  VALID    completed_unaided             2        1   5527  22.6
LOO-02 01_INTERVIEW_MECHANISM      3  INVALID  escalated_unanswered            3        0   4669  18.5
LOO-03 02_PUMP_PROJECT_STATUS      3  INVALID  escalated_unanswered            0        0   6014  24.6
LOO-04 03_CFO_MANDATE_LAYERS       3  VALID    completed_unaided             3        0   5223  16.6
ADD-01 QUALITY_SCORECARD           5  VALID    completed_unaided             4        0   9016  28.8
ADD-02 WORKFLOW_REPORT             5  VALID    completed_unaided             4        0   9364  43.6
ADD-03 50_u5_dossier               5  VALID    completed_unaided             4        0   6899  17.5
ADD-04 30_u3_brand                 5  INVALID  escalated_unanswered            5        0   7314  19.3
SINGLE-01 01_INTERVIEW             1  INVALID  escalated_unanswered            0        0   4136  16.0
SINGLE-02 02_PUMP_PROJECT_STATUS   1  INVALID  escalated_unanswered            1        0   4059  18.3
SINGLE-03 03_CFO_MANDATE_LAYERS    1  INVALID  escalated_unanswered            1        1   3964  14.7
```

Labels re-read under the split taxonomy (11 files): NECESSARY_FOR_COMPLETION 2,
NECESSARY_FOR_VALIDITY 0, IRRELEVANT 5, HARMFUL 1, UNKNOWN 3, UNSTABLE 0 (union 2). The old
single-label report is kept beside this one as `labels.v1-taxonomy.json`.

* NECESSARY_FOR_COMPLETION: `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md`,
  `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md`
  - removing either made the worker ESCALATE instead of answering. **No file was shown to be
  necessary for VALIDITY**, which is the fact a packet cut actually needs. **And these were single
  observations:** the 3-repeat experiment below shows both of them falling to UNSTABLE.
* IRRELEVANT: `99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md`, `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md`,
  `QUALITY_SCORECARD.md`, `WORKFLOW_REPORT.md`, `50_u5_dossier/U5_IP_DOSSIER.md`.
* HARMFUL: `30_u3_brand/U3_BRAND_IDENTITY.md` (ADD-04 escalated - the brand text contradicted the idea).
* UNKNOWN: `20_u2_ip_draft`, `40_u4_financial`, `60_u6_quality_gate` - outside the add-one cap, never run.

Score:

* rule scorer: p@1 1.0 / r@1 0.5, p@3 0.667 / r@3 1.0, p@5 0.4 / r@5 1.0;
  top-1 alone INVALID (SINGLE-01 escalated), top-3 alone (LOO-01) VALID.
* planner incumbent: k=4, precision 0.5, recall 1.0, its own set VALID, **1 file wasted** vs the
  smallest valid set. Rule scorer beats it on precision@3 (0.667 vs 0.5) on the same labels.
* Spearman(JEV score, importance) = **0.756** over 8 rankable files.

### What the numbers do and do not say

1. The contract validates SHAPE (headings, table, length), so the labels are contract-necessity,
   not groundedness. `cite_in` / `cite_out` columns are a separate DIAGNOSTIC: FULL cited 4 of 4
   in-subset files and 0 outside it, and LOO-01 cited one file it did not have.
2. The four `99_inputs` files score 0.6406 / 0.6397 / 0.6377 / 0.6343 - a 0.9e-3 spread. p@1 = 1.0
   is therefore not a margin anyone should trust; the useful signal is p@3 = 0.667 and r@3 = 1.0.
3. 6 of 13 runs stopped by ESCALATION. That is the worker refusing to answer on thin evidence, not
   a harness failure, and it counts as a verdict (the stage did not produce a valid artefact).
   Only `errored` (provider/planner/timeout/no manifest) yields UNKNOWN.
4. EMPTY failing the contract is the floor working: with no evidence the worker does not produce
   the declared section headings at all.

## The decisive experiment: does a 2-file packet hold? (`forest-u1-20261027-minimal`)

The first experiment said "01_INTERVIEW and 02_STATUS are necessary, so maybe a 2-file packet is
enough - and evidence tokens would halve". That was never tested: no variant ran those two files
alone. This experiment tests exactly that, with 3 repeats per variant: 5 variants x 3 = **15 runs**,
all under `_warehouse/tools/gaot1/runs/cf-forest-u1-20261027-minimal-*` (one run dir per repeat).

**ANSWER: NO. The 2-file packet does not hold, and the token saving is 14.5% - not a halving.**

```
variant    files  valid  outcomes across the 3 repeats              tok mean  vs FULL   s mean
FULL           4   2/3   valid, valid, invalid_output_contract        5,636       0     72.0
MINIMAL        2   1/3   ESCALATED, valid, ESCALATED                  4,821    -815   36.4
LOO-01 (no 01_INTERVIEW) 3  1/3  ESCALATED, valid, ESCALATED          5,065    -571   29.2
LOO-02 (no 02_STATUS)    3  3/3  valid, valid, valid                  5,575     -61   48.7
EMPTY          0   0/3   invalid_output_contract x3                    3,433  -2,203   47.8
```

* **MINIMAL escalated in 2 of 3 runs.** It delivers where FULL delivers (both have one valid run)
  but it stops twice as often, so it does NOT reproduce the 4-file packet. The two files are at
  best necessary-for-COMPLETION, and even that is not stable: `01_INTERVIEW`'s own removal went
  1/3 valid (escalated twice), which is what the single run in the first experiment had called
  "necessary". `02_STATUS`'s removal went **3/3 valid** - the first experiment's escalation was a
  single sample, not a property of the file.
* **No file gets a necessity label at all on this data: both are `UNSTABLE`.** `02_STATUS` is
  blocked by the BASELINE (`blocked_by: "baseline"`): FULL itself failed the contract in repeat 3,
  so every removal contrast has no stable reference. That is the strongest thing 3 repeats bought -
  the 4-file packet is not deterministic either (2/3).
* **Token delta: -815 tokens per run (-14.5%), 5,636 -> 4,821.** Not a halving, and the mean hides
  the fact that MINIMAL's *valid* run used 4,639 tokens while FULL's two valid runs used 5,742 and
  5,851. The four input files total 5,979 chars; the prompt is dominated by task, role, contract
  and the reply, not by which four small files are attached.
* **n=3 cannot establish a proportion.** Two-sided Fisher exact: FULL 2/3 vs MINIMAL 1/3 p = 1.0,
  vs LOO-02 3/3 p = 1.0, vs EMPTY 0/3 p = 0.4. Three repeats are enough to REVEAL instability and
  not enough to rank packets. Separating 2/3 from 3/3 needs an order of magnitude more runs.
* **The lead worth chasing is not MINIMAL.** The 3-file set with `02_STATUS` removed is 3/3 valid at
  5,575 tokens (-1.1%). At n=3 that is indistinguishable from FULL (p = 1.0), so it is a hypothesis,
  not a result.
* Cost: 15 runs, ~11.4 min wall clock (mean 48s, slower than the first experiment's 19s - the box
  was under load). Three repeats means three times the dispatch cost for every label, which is the
  price of not labelling from one observation.

**Do not cut the packet on the first experiment's NECESSARY labels.** They were
necessary-for-completion at n=1, and at n=3 the 2-file set that follows from them fails.

## Projected cost to label 20 units

Per unit, variants = `1 FULL + 1 EMPTY + |FULL| LOO + min(4, outside) ADD + 3 SINGLE`.
At U1's shape (4-file FULL) that is 13 runs/unit, so 260 runs for 20 units:

* **~1.4 hours** at the measured mean of 19.1s per variant (4,966s), single-threaded;
* a unit with an 8-file FULL is 17 runs/unit -> 340 runs -> **~1.8 hours**;
* wall clock, not dollars: the subscription prices this model at $0/token (all 75,005 tokens
  recorded, cost_measured=true, $0.000000).

The runs are sequential on purpose (one Ollama endpoint, and ordering keeps the matrix readable);
`driver.py` is resumable, so a 2-hour batch can be stopped and continued without re-running
anything that already has a `results/*.rep<k>.json`. Multiply all of the above by the repeat count:
`--repeats 3` is 3x the dispatch cost, and that is the minimum price of a label that is not one
observation.
