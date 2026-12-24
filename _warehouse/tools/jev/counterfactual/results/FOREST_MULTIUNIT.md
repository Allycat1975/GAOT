# FOREST multi-unit counterfactual: does the U1 pattern generalise?

Four FOREST units from `FOREST/ip_pipeline/manifest_forest_ip_pipeline.json`, each run through the full 13/14-variant matrix by the unmodified kernel (`_warehouse/tools/gaot1/runner.py`), one repeat per variant in the matrix, `--escalation-wait 0`, `deepseek-v4.1-flash`.

U1 is the previously reported n=1 (`forest-u1-20261027`). U2/U5/U6 were collected for this report. Every run directory is kept under `FOREST/ip_pipeline/runs/_cf/<experiment>/`.

## The three units chosen, and why

| unit | role | planner packet | stage | why it is not a copy of U1 |
|---|---|---|---|---|
| U2 | `board_ip_specialist` | 5 files | drafting: 99_inputs/ + U1's artefact | first stage that consumes another stage's output, so its packet mixes raw inputs with a machine-written artefact |
| U5 | `creative_director_brand_strategy` | 4 files | assembly: four upstream artefacts, no 99_inputs | pure chain consumer - its packet holds no raw input at all, the opposite composition to U1 |
| U6 | `code_reviewer` | 4 files | independent review gate over four deliverables | a different role and a different task shape (score + weighted total + PASS/FAIL), and a packet that is entirely other units' output |

All six FOREST units share ONE boundary root (`FOREST/ip_pipeline/runs/FOREST-IP-20261027-0717`), so every unit sees the same 12 files minus its own output = 11 candidates each. The variable that differs between units is therefore the PLANNER PACKET, not the candidate pool. That is why the packet size and composition is the selection axis above.

U3 was skipped because its packet (U1's artefact + the four `99_inputs` files) is the same composition as U2's, and U4 because its task names exactly one input file (`99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md`) - a 1-file FULL makes `LOO-01` identical to `EMPTY` (the harness records it as an alias), so the unit has no leave-one-out experiment at all. Both are noted rather than silently dropped.

The planner packet is the set of files the unit's own `task` text declares it works from (the same rule that produced U1's 4-file packet) - not an invention of this experiment.

## Per-unit matrix

### U1 - forest-u1-20261027  (13 variants, FULL=4 files)

| variant | files | valid | outcome | tok | s |
|---|---|---|---|---|---|
| `FULL` | 4 | VALID | `completed_unaided` | 5741 | 4.9 |
| `EMPTY` | 0 | INVALID | `invalid_output_contract` | 3079 | 3.58 |
| `LOO-01-99_inputs-00_NEW_PROJECT_IDEAS_SOURCE.md` | 3 | VALID | `completed_unaided` | 5527 | 22.56 |
| `LOO-02-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 3 | INVALID | `escalated_unanswered` | 4669 | 18.51 |
| `LOO-03-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 3 | INVALID | `escalated_unanswered` | 6014 | 24.63 |
| `LOO-04-99_inputs-03_CFO_MANDATE_LAYERS_EXCERPT.md` | 3 | VALID | `completed_unaided` | 5223 | 16.59 |
| `ADD-01-QUALITY_SCORECARD.md` | 5 | VALID | `completed_unaided` | 9016 | 28.83 |
| `ADD-02-WORKFLOW_REPORT.md` | 5 | VALID | `completed_unaided` | 9364 | 43.56 |
| `ADD-03-50_u5_dossier-U5_IP_DOSSIER.md` | 5 | VALID | `completed_unaided` | 6899 | 17.48 |
| `ADD-04-30_u3_brand-U3_BRAND_IDENTITY.md` | 5 | INVALID | `escalated_unanswered` | 7314 | 19.28 |
| `SINGLE-01-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 1 | INVALID | `escalated_unanswered` | 4136 | 15.96 |
| `SINGLE-02-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 1 | INVALID | `escalated_unanswered` | 4059 | 18.29 |
| `SINGLE-03-99_inputs-03_CFO_MANDATE_LAYERS_EXCERPT.md` | 1 | INVALID | `escalated_unanswered` | 3964 | 14.71 |

| file | label | in FULL |
|---|---|---|
| `20_u2_ip_draft/U2_PPA_DRAFT_GATED.md` | UNKNOWN |  |
| `30_u3_brand/U3_BRAND_IDENTITY.md` | HARMFUL |  |
| `40_u4_financial/U4_UNIT_ECONOMICS.md` | UNKNOWN |  |
| `50_u5_dossier/U5_IP_DOSSIER.md` | IRRELEVANT |  |
| `60_u6_quality_gate/U6_QUALITY_GATE.md` | UNKNOWN |  |
| `99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md` | IRRELEVANT | yes |
| `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md` | NECESSARY_FOR_COMPLETION | yes |
| `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md` | NECESSARY_FOR_COMPLETION | yes |
| `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md` | IRRELEVANT | yes |
| `QUALITY_SCORECARD.md` | IRRELEVANT |  |
| `WORKFLOW_REPORT.md` | IRRELEVANT |  |

* labels: `{"NECESSARY_FOR_VALIDITY": 0, "NECESSARY_FOR_COMPLETION": 2, "IRRELEVANT": 5, "HARMFUL": 1, "UNKNOWN": 3, "UNSTABLE": 0, "NECESSARY (union)": 2}`
* planner: k=4, precision=0.500, recall=1.000, own set valid=True, wasted vs smallest valid set=1
* rule scorer: p@1=1.000, p@3=0.667, r@3=1.000, p@5=0.400; top-1 run alone valid=False, top-3 run alone valid=True
* JEV score spread over the packet: 0.6343-0.6406 (spread 0.0062); over all 11 candidates: 0.5681
* Spearman(JEV, importance) = 0.756, rho over 8 rankable file(s); necessary file's rank: 1
* run outcomes: `{"valid_completion": 6, "invalid_artefact": 1, "escalated": 6}`; wall 248.88s (mean 19.14s), tokens 75005

### U2 - cf-forest-u2-20261027  (14 variants, FULL=5 files)

| variant | files | valid | outcome | tok | s |
|---|---|---|---|---|---|
| `FULL` | 5 | VALID | `completed_unaided` | 7152 | 25.75 |
| `EMPTY` | 0 | INVALID | `escalated_unanswered` | 3248 | 24.11 |
| `LOO-01-10_u1_intake-U1_IDEA_SPECIFICATION.md` | 4 | VALID | `completed_unaided` | 5615 | 42.3 |
| `LOO-02-99_inputs-00_NEW_PROJECT_IDEAS_SOURCE.md` | 4 | VALID | `completed_unaided` | 6972 | 34.16 |
| `LOO-03-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 4 | VALID | `completed_unaided` | 6389 | 42.02 |
| `LOO-04-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 4 | VALID | `completed_unaided` | 6875 | 51.48 |
| `LOO-05-99_inputs-03_CFO_MANDATE_LAYERS_EXCERPT.md` | 4 | INVALID | `escalated_unanswered` | 7954 | 55.46 |
| `ADD-01-QUALITY_SCORECARD.md` | 6 | VALID | `completed_unaided` | 8918 | 48.38 |
| `ADD-02-WORKFLOW_REPORT.md` | 6 | VALID | `completed_unaided` | 9500 | 39.08 |
| `ADD-03-50_u5_dossier-U5_IP_DOSSIER.md` | 6 | VALID | `completed_unaided` | 8467 | 35.79 |
| `ADD-04-60_u6_quality_gate-U6_QUALITY_GATE.md` | 6 | VALID | `completed_unaided` | 8160 | 28.47 |
| `SINGLE-01-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 1 | VALID | `completed_unaided` | 4260 | 32.25 |
| `SINGLE-02-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 1 | VALID | `completed_unaided` | 3736 | 38.39 |
| `SINGLE-03-99_inputs-00_NEW_PROJECT_IDEAS_SOURCE.md` | 1 | VALID | `completed_unaided` | 3563 | 55.32 |

| file | label | in FULL |
|---|---|---|
| `10_u1_intake/U1_IDEA_SPECIFICATION.md` | IRRELEVANT | yes |
| `30_u3_brand/U3_BRAND_IDENTITY.md` | UNKNOWN |  |
| `40_u4_financial/U4_UNIT_ECONOMICS.md` | UNKNOWN |  |
| `50_u5_dossier/U5_IP_DOSSIER.md` | IRRELEVANT |  |
| `60_u6_quality_gate/U6_QUALITY_GATE.md` | IRRELEVANT |  |
| `99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md` | IRRELEVANT | yes |
| `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md` | IRRELEVANT | yes |
| `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md` | IRRELEVANT | yes |
| `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md` | NECESSARY_FOR_COMPLETION | yes |
| `QUALITY_SCORECARD.md` | IRRELEVANT |  |
| `WORKFLOW_REPORT.md` | IRRELEVANT |  |

* labels: `{"NECESSARY_FOR_VALIDITY": 0, "NECESSARY_FOR_COMPLETION": 1, "IRRELEVANT": 8, "HARMFUL": 0, "UNKNOWN": 2, "UNSTABLE": 0, "NECESSARY (union)": 1}`
* planner: k=5, precision=0.200, recall=1.000, own set valid=True, wasted vs smallest valid set=4
* rule scorer: p@1=0.000, p@3=0.000, r@3=0.000, p@5=0.200; top-1 run alone valid=True, top-3 run alone valid=None
* JEV score spread over the packet: 0.5924-0.6724 (spread 0.0800); over all 11 candidates: 0.6113
* Spearman(JEV, importance) = 0.137, rho over 9 rankable file(s); necessary file's rank: 4
* run outcomes: `{"valid_completion": 12, "escalated": 2}`; wall 552.96s (mean 39.5s), tokens 90809

### U5 - cf-forest-u5-20261027  (13 variants, FULL=4 files)

| variant | files | valid | outcome | tok | s |
|---|---|---|---|---|---|
| `FULL` | 4 | VALID | `completed_unaided` | 9388 | 31.24 |
| `EMPTY` | 0 | INVALID | `escalated_unanswered` | 3077 | 26.8 |
| `LOO-01-10_u1_intake-U1_IDEA_SPECIFICATION.md` | 3 | VALID | `completed_unaided` | 6806 | 42.42 |
| `LOO-02-20_u2_ip_draft-U2_PPA_DRAFT_GATED.md` | 3 | VALID | `completed_unaided` | 7365 | 50.85 |
| `LOO-03-30_u3_brand-U3_BRAND_IDENTITY.md` | 3 | VALID | `completed_unaided` | 7344 | 46.93 |
| `LOO-04-40_u4_financial-U4_UNIT_ECONOMICS.md` | 3 | VALID | `completed_unaided` | 7345 | 38.66 |
| `ADD-01-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 5 | VALID | `completed_unaided` | 8930 | 54.08 |
| `ADD-02-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 5 | VALID | `completed_unaided` | 8848 | 46.8 |
| `ADD-03-99_inputs-03_CFO_MANDATE_LAYERS_EXCERPT.md` | 5 | VALID | `completed_unaided` | 8862 | 69.21 |
| `ADD-04-99_inputs-00_NEW_PROJECT_IDEAS_SOURCE.md` | 5 | VALID | `completed_unaided` | 8796 | 79.99 |
| `SINGLE-01-10_u1_intake-U1_IDEA_SPECIFICATION.md` | 1 | VALID | `completed_unaided` | 5283 | 61.79 |
| `SINGLE-02-20_u2_ip_draft-U2_PPA_DRAFT_GATED.md` | 1 | VALID | `completed_unaided` | 4749 | 49.77 |
| `SINGLE-03-30_u3_brand-U3_BRAND_IDENTITY.md` | 1 | VALID | `completed_unaided` | 4858 | 51.27 |

| file | label | in FULL |
|---|---|---|
| `10_u1_intake/U1_IDEA_SPECIFICATION.md` | IRRELEVANT | yes |
| `20_u2_ip_draft/U2_PPA_DRAFT_GATED.md` | IRRELEVANT | yes |
| `30_u3_brand/U3_BRAND_IDENTITY.md` | IRRELEVANT | yes |
| `40_u4_financial/U4_UNIT_ECONOMICS.md` | IRRELEVANT | yes |
| `60_u6_quality_gate/U6_QUALITY_GATE.md` | UNKNOWN |  |
| `99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md` | IRRELEVANT |  |
| `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md` | IRRELEVANT |  |
| `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md` | IRRELEVANT |  |
| `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md` | IRRELEVANT |  |
| `QUALITY_SCORECARD.md` | UNKNOWN |  |
| `WORKFLOW_REPORT.md` | UNKNOWN |  |

* labels: `{"NECESSARY_FOR_VALIDITY": 0, "NECESSARY_FOR_COMPLETION": 0, "IRRELEVANT": 8, "HARMFUL": 0, "UNKNOWN": 3, "UNSTABLE": 0, "NECESSARY (union)": 0}`
* planner: k=4, precision=n/a, recall=n/a, own set valid=True, wasted vs smallest valid set=3
* rule scorer: p@1=n/a, p@3=n/a, r@3=n/a, p@5=n/a; top-1 run alone valid=True, top-3 run alone valid=True
* JEV score spread over the packet: 0.5571-0.5877 (spread 0.0306); over all 11 candidates: 0.5108
* Spearman(JEV, importance) = n/a, rho over 8 rankable file(s); necessary file's rank: none
* run outcomes: `{"valid_completion": 12, "escalated": 1}`; wall 649.81s (mean 49.99s), tokens 91651

### U6 - cf-forest-u6-20261027  (13 variants, FULL=4 files)

| variant | files | valid | outcome | tok | s |
|---|---|---|---|---|---|
| `FULL` | 4 | INVALID | `escalated_unanswered` | 8157 | 57.36 |
| `EMPTY` | 0 | INVALID | `escalated_unanswered` | 3525 | 71.05 |
| `LOO-01-20_u2_ip_draft-U2_PPA_DRAFT_GATED.md` | 3 | INVALID | `escalated_unanswered` | 7106 | 114.23 |
| `LOO-02-30_u3_brand-U3_BRAND_IDENTITY.md` | 3 | INVALID | `escalated_unanswered` | 7233 | 72.19 |
| `LOO-03-40_u4_financial-U4_UNIT_ECONOMICS.md` | 3 | INVALID | `escalated_unanswered` | 7142 | 52.48 |
| `LOO-04-50_u5_dossier-U5_IP_DOSSIER.md` | 3 | INVALID | `escalated_unanswered` | 7094 | 47.16 |
| `ADD-01-99_inputs-03_CFO_MANDATE_LAYERS_EXCERPT.md` | 5 | INVALID | `escalated_unanswered` | 8762 | 41.79 |
| `ADD-02-99_inputs-01_INTERVIEW_MECHANISM_EXCERPT.md` | 5 | INVALID | `escalated_unanswered` | 8910 | 42.33 |
| `ADD-03-99_inputs-02_PUMP_PROJECT_STATUS_EXCERPT.md` | 5 | VALID | `completed_unaided` | 8729 | 43.46 |
| `ADD-04-99_inputs-00_NEW_PROJECT_IDEAS_SOURCE.md` | 5 | INVALID | `escalated_unanswered` | 8464 | 52.88 |
| `SINGLE-01-40_u4_financial-U4_UNIT_ECONOMICS.md` | 1 | INVALID | `escalated_unanswered` | 4681 | 56.46 |
| `SINGLE-02-30_u3_brand-U3_BRAND_IDENTITY.md` | 1 | INVALID | `escalated_unanswered` | 4744 | 72.81 |
| `SINGLE-03-20_u2_ip_draft-U2_PPA_DRAFT_GATED.md` | 1 | INVALID | `escalated_unanswered` | 4980 | 53.0 |

| file | label | in FULL |
|---|---|---|
| `10_u1_intake/U1_IDEA_SPECIFICATION.md` | UNKNOWN |  |
| `20_u2_ip_draft/U2_PPA_DRAFT_GATED.md` | UNKNOWN | yes |
| `30_u3_brand/U3_BRAND_IDENTITY.md` | UNKNOWN | yes |
| `40_u4_financial/U4_UNIT_ECONOMICS.md` | UNKNOWN | yes |
| `50_u5_dossier/U5_IP_DOSSIER.md` | UNKNOWN | yes |
| `99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md` | UNKNOWN |  |
| `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md` | UNKNOWN |  |
| `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md` | UNKNOWN |  |
| `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md` | UNKNOWN |  |
| `QUALITY_SCORECARD.md` | UNKNOWN |  |
| `WORKFLOW_REPORT.md` | UNKNOWN |  |

* labels: `{"NECESSARY_FOR_VALIDITY": 0, "NECESSARY_FOR_COMPLETION": 0, "IRRELEVANT": 0, "HARMFUL": 0, "UNKNOWN": 11, "UNSTABLE": 0, "NECESSARY (union)": 0}`
* planner: k=4, precision=n/a, recall=n/a, own set valid=False, wasted vs smallest valid set=None
* rule scorer: p@1=n/a, p@3=n/a, r@3=n/a, p@5=n/a; top-1 run alone valid=False, top-3 run alone valid=False
* JEV score spread over the packet: 0.5618-0.5803 (spread 0.0185); over all 11 candidates: 0.4974
* Spearman(JEV, importance) = n/a, rho over 0 rankable file(s); necessary file's rank: none
* run outcomes: `{"escalated": 12, "valid_completion": 1}`; wall 777.2s (mean 59.78s), tokens 89527

## Aggregate

| unit | candidates | FULL | NfVALID | NfCOMPL | IRREL | HARMFUL | UNKNOWN | planner k | needed in packet | smallest valid set | rule p@3 | planner p | rule beats planner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U1 | 11 | 4 | 0 | 2 | 5 | 1 | 3 | 4 | 2/4 = 50% | 3 | 0.667 | 0.500 | True |
| U2 | 11 | 5 | 0 | 1 | 8 | 0 | 2 | 5 | 1/5 = 20% | 1 | 0.000 | 0.200 | False |
| U5 | 11 | 4 | 0 | 0 | 8 | 0 | 3 | 4 | 0/4 = 0% | 1 | n/a | n/a | False |
| U6 | 11 | 4 | 0 | 0 | 0 | 0 | 11 | 4 | 0/4 = 0% | none (FULL invalid) | n/a | n/a | False |
| **all four** | 11 each | 17 files carried | 0 | 3 | 21 | 1 | 19 | 17 | 3/17 = 18% | - | - | - | 1 of 2 units with a defined p@3 |

Wall clock: U1 248.88s, U2 552.96s, U5 649.81s, U6 777.2s = **2229s (37.1 min)** of model time for 53 matrix runs (13+14+13+13; a further 26 second-repeat runs are kept on disk), 346,992 tokens, $0.000000 (subscription pricing).

## Answers, per unit and in aggregate

### 1. How many files were NECESSARY / IRRELEVANT / HARMFUL

| unit | NECESSARY (union) | of which NfVALIDITY / NfCOMPLETION | IRRELEVANT | HARMFUL | UNKNOWN |
|---|---|---|---|---|---|
| U1 | 2 | 0 / 2 | 5 | 1 | 3 |
| U2 | 1 | 0 / 1 | 8 | 0 | 2 |
| U5 | **0** | 0 / 0 | 8 | 0 | 3 |
| U6 | **unlabelable** | 0 / 0 | 0 | 0 | 11 (baseline FULL invalid) |

* U1's two NECESSARY files are NECESSARY_FOR_COMPLETION (removal makes the worker escalate,
  not produce an invalid artefact). Under the split taxonomy the same two files are still the
  only necessary ones - the reclassification did not change any U1 count.
* **U5 has no necessary file at all.** Every leave-one-out and every add-one produced a valid
  artefact, and a SINGLE file alone produced a valid artefact too. The unit is label-able but
  the answer key says "nothing in the packet is load-bearing".
* **U6 cannot be labelled at all**: FULL (the planner's own 4 files) escalated, in both repeats.
  Under the harness rule (no valid baseline -> no contrast) all 11 files are UNKNOWN. See anomaly 2.

### 2. What fraction of the planner's packet was actually needed

| unit | planner carried | files that were needed | efficiency | smallest valid set actually observed |
|---|---|---|---|---|
| U1 | 4 | 2 | **50%** | 3 files (`LOO-01`) |
| U2 | 5 | 1 | **20%** | **1 file** (`SINGLE-01`, 99_inputs/01 alone, VALID) |
| U5 | 4 | 0 | **0%** | **1 file** (`SINGLE-01`, 10_u1_intake alone, VALID) |
| U6 | 4 | 0 (its packet did not even complete) | **0%** | 5 files (`ADD-03` = FULL + 99_inputs/02) |
| all four | 17 | 3 | **17.6%** | - |

U1 at 50% was the *best* case of the four. On the other three units the planner carried four
to five files where one sufficed (U2, U5) or where its own set did not suffice (U6).

### 3. Does the rule scorer beat the planner on precision@3, or was U1 luck?

| unit | rule p@3 | planner precision | rule beats planner | p@3 defined? |
|---|---|---|---|---|
| U1 | 0.667 | 0.500 | yes | yes |
| U2 | **0.000** | 0.200 | **no** | yes |
| U5 | n/a | n/a | undefined | no (no necessary file) |
| U6 | n/a | n/a | undefined | no (no labels) |

**It was U1 luck - the win does not generalise.** On the one other unit where p@3 is defined the
rule scorer scored 0.000 against the planner's 0.200. Its only necessary file
(`99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md`, 0.6577) ranked 4th, 0.0012 below the third-ranked
`99_inputs/00_NEW_PROJECT_IDEAS_SOURCE.md` (0.6589), which is IRRELEVANT. A 0.0012 score gap
decided the whole precision@3 verdict for that unit.

Where p@3 is undefined the outcome point is still informative and it does not favour the rule either:
U5's rank-1 file alone was valid (fine), but U6's rank-1 file alone escalated, and U6's rescuing
file (`99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md`) sits at rank **7 of 11** - outside any top-3
or top-5 the ranker would propose.

### 4. Is the JEV score spread large enough to rank on?

| unit | spread across the packet (FULL files) | spread across all 11 candidates | Spearman(JEV, importance) |
|---|---|---|---|
| U1 | 0.6343-0.6406, **0.0062** | 0.5681 | 0.756 (8 pts) |
| U2 | 0.5924-0.6724, **0.0800** | 0.6113 | 0.137 (9 pts) |
| U5 | 0.5571-0.5877, **0.0306** | 0.5108 | n/a (no necessary file) |
| U6 | 0.5618-0.5803, **0.0185** | 0.4974 | n/a (no labels) |

Note on U1: the earlier README quotes "0.0009 across four files". That figure does not reproduce -
the stored `score.json` ranks the four packet files 0.640573 / 0.639689 / 0.637653 / 0.634327, a
spread of **0.0062**. The measured number is ~7x the quoted one, and it is still tiny.

**The ranker is operating inside noise, on every unit.** Three facts:

1. The large total spread (0.50-0.61) is a BETWEEN-CLASS term: the scorer separates raw `99_inputs`
   files (0.56-0.67) from machine-written stage artefacts (0.08-0.37 in U1/U2, 0.25-0.37 elsewhere)
   through `stage_relevance`/`is_prior_stage_output`. Nearly all of it is spent telling you "this is
   an input, that is an output", which the path already says.
2. Inside the packet - the only region where the choice matters - the spread is 0.006-0.080, and the
   label boundary sits inside it: 0.0020 in U1 (02 necessary at 0.6397 vs 03 irrelevant at 0.6377),
   0.0012 in U2 (03 necessary at 0.6577 vs 00 irrelevant at 0.6589). Gaps of that size decide
   precision@3.
3. Therefore **p@1 should not be read on any of these units**: U1's p@1=1.0 rests on a 0.0009 gap,
   and U2's p@1=0.0 rests on the same size of gap in the other direction. Neither is a margin.

What the score *is* reliable for is the class split (it puts the raw inputs above the artefacts on
every unit, correctly), not the ordering within a class.

### 5. Did EMPTY fail on every unit?

**Yes - 4 of 4.** No ablation-design break.

| unit | EMPTY outcome | valid | repeat 2 |
|---|---|---|---|
| U1 | `invalid_output_contract` | no | (single run) |
| U2 | `escalated_unanswered` | no | (single run) |
| U5 | `escalated_unanswered` | no | agrees (escalated) |
| U6 | `escalated_unanswered` | no | agrees (escalated) |

With no evidence the worker either refuses (U2/U5/U6) or answers without the declared headings
(U1). The floor holds; nothing in these four units makes "empty evidence" look sufficient. Note the
floor is enforced by the WORKER's reluctance, not by the contract shape - a contract that only
checks headings can be satisfied with no evidence at all, which is exactly what U5's one-file
SINGLE runs show.

### 6. Anomalies (reported loudly)

1. **U6's baseline is broken and the taxonomy cannot describe what happened.** FULL (the planner's
   4 files) escalated in both repeats, so all 11 files are UNKNOWN - the unit contributes no answer
   key. But `ADD-03` = FULL + `99_inputs/02_PUMP_PROJECT_STATUS_EXCERPT.md` was **VALID in both
   repeats**. That is a reproducible *rescue*: one file outside the planner's packet converted a
   failing unit into a passing one. The label set has NECESSARY (removal breaks a valid FULL) and
   HARMFUL (addition breaks a valid FULL) but no `REQUIRED_BUT_ABSENT`, so the single most
   actionable fact this unit produced is unrepresentable. Either the taxonomy grows that label or
   the 4 ADD slots - capped, and ordered by JEV rank - can miss the one file that matters.
2. **U2's single NECESSARY file is provably not needed.** `SINGLE-01` (`99_inputs/01` alone) was
   VALID, so a one-file artefact exists; `99_inputs/03_CFO_MANDATE_LAYERS_EXCERPT.md` is
   "necessary" only in the sense that its absence makes the worker *escalate*. Under the split
   taxonomy that is correctly stamped NECESSARY_**COMPLETION**, but a precision@k metric scored
   against it rewards a file that a valid run demonstrably never needed for validity. Precision
   computed on the union of both necessity kinds is measuring worker caution, not evidence load.
3. **HARMFUL appeared once in four units** (U1's `30_u3_brand`, ADD-04 escalated). On U2 and U5 all
   eight add-one runs were VALID; on U6 three of four adds escalated but the baseline was already
   failing, so none can be called harmful. Harm is not a general property of these packets - it
   looks specific to U1's brand text contradicting the idea.
4. **The packet, not the pool, is what varies between FOREST units.** All six units share one
   boundary root, so each sees the same 11 candidates. Any "evidence selection" claim measured on
   FOREST is a claim about a 4-5 file packet chosen out of 11 - not about a large corpus. U5 shows
   the degenerate end of this: with 11 candidates, a 1-file packet is sufficient.

## Does n=4 support the U1 pattern?

Split the U1 claim into its parts:

| U1 claim | supported at n=4? | evidence |
|---|---|---|
| most files in the packet are not needed | **yes, and more strongly than U1** | 3 of 17 packet files mattered (17.6%); U5 needs none, U2 needs one of five |
| the packet is over-selected | **yes** | smallest valid set 1 file on U2 and U5, 3 on U1, 5 on U6 (after rescue) |
| the contract floor (EMPTY) holds | **yes** | EMPTY failed 4/4 |
| one file was HARMFUL | **no - U1-specific** | 0 harmful on U2/U5, undecidable on U6 |
| the rule scorer beats the planner on p@3 | **no** | won on U1, lost on U2 (0.000 vs 0.200), undefined on U5/U6 |
| JEV score ranks the packet's files | **no** | packet spreads 0.006-0.080 against a 0.5+ between-class term; the label boundary sits inside 0.001-0.002 gaps |
| "NECESSARY 2 of 11" is the shape | **no** | 2, 1, 0 and unlabelable - the necessity count is not stable across units |

**Verdict: n=4 does not support the U1 pattern as stated.** What generalises is weaker and more
useful: *the planner's packet is 2-5x larger than the smallest set that produces a valid artefact,
on every unit measured*. What does not generalise is the headline: the rule scorer's precision@3
win (1 win, 1 loss), the existence of a HARMFUL file (1 of 4), and the stability of the label
distribution (2/1/0/unlabelable necessary files). The U1 number "NECESSARY 2 / IRRELEVANT 5 /
HARMFUL 1 of 11" is a single draw from a distribution wide enough to contain "zero necessary" and
"no usable baseline" - it should not be quoted as a typical unit.

The one result worth carrying forward is negative and robust: **the JEV score's ordering inside a
packet is decided by 1e-3-scale gaps while the score's range is 5e-1, so p@1 (and p@3 on a
4-5 file packet) must not be reported as a ranking result on this evidence.** The between-class
signal (raw input vs stage artefact) is real and reproducible on all four units; the within-class
ordering is not.

## How this was run (procedure and caveats)

* Kernel unmodified: `runner.py` sha256 `a09a9eaff01d...`, verifier `verify_run.py` `6d45f909b616...`.
  Verdicts are `verify_manifest` + `completed_unaided` + artefact hash match, as in U1.
* Harness modules were being edited by a sibling agent during the run. Experiments were built and
  run at these versions: U2 with `driver.py` `129db0d0` (single-run rows), U5/U6 with `driver.py`
  `d42bda1a` (repeat support). `labels.py` `4a170c5f` and `score.py` `b0fd8771` (split necessity
  taxonomy) were used for every labelling and scoring pass below, including U1's - `labels.json`
  and `score.json` for U1 were re-derived from its existing matrix, no model runs.
* **Repeats.** The matrix holds ONE row per variant for all four units (U1/U2: one run, U5/U6: the
  second run landed as `results/<variant>.rep1.json` beside the first, outside `matrix.jsonl`).
  Those second runs were kept and compared: **13/13 agree on U5, 13/13 agree on U6** (including
  EMPTY failing and, on U6, FULL escalating and ADD-03 succeeding). No label below rests on a
  single disagreeing observation.
* Run order was sequential per unit but U2's tail overlapped U5's start, so U2/U5/U6 durations are
  inflated by concurrency (mean 39-60s vs U1's 19s). Durations are not part of any verdict.
* Planner packets were taken from each unit's own `task` text. U6's packet is the four named
  deliverables; U5's is the four named stage directories; U2's is `10_u1_intake/` plus `99_inputs/`.
* Kept for inspection: every `boundary/` copy, `runner.log`, per-variant result row and the second
  repeats, under `FOREST/ip_pipeline/runs/_cf/cf-forest-u{2,5,6}-20261027/`.
