# JEV decision-model bake-off rig

One `DecisionModel` interface, three adapters, a scoring runner, and our own shadow decisions as
cases. Built to be run the moment a key arrives; everything here is exercised today against fakes.

`delegation.py` owns the vocabulary — `c(s)`, `tau_d = max(0, q_L - dC/V)`, `ChosenConfidence`,
`CalibrationCorpus.fit()` — and this package never invents a second one. A model that cannot return
`p(o|s)` comes out of `ChosenConfidence` with `probability=None`, `delegable=False`, coverage `0.0`,
and a line in the report saying it cannot be delegated to at any threshold.

## Layout

```
bakeoff/
  protocol.py              DecisionModel protocol, ModelAnswer, coerce_answer, ModelUnavailable
  metrics.py               accuracy, coverage, acc@coverage(50/70/90/95), ECE, overconfidence, Brier
  runner.py                cases x models -> JSONL (atomic) + report JSON; CLI
  adapters/
    typesafe_jev.py        typesafe/jev-1.14 over the OpenRouter alpha decision endpoint
    agentdecision_local.py JevAgentHarness/AgentDecision-4B, local, refuses on hardware
    rule_scorer.py         our evidence scorer as the zero-cost baseline
  cases/
    build_cases.py         shadow records -> cases; AgentDecisionBench loader
    shadow_cases.jsonl     83 cases (75 answerable, 0 with an answer key)
    adb_cases.jsonl        3,939 cases, every one keyed (69 options each)
  tests/test_bakeoff.py    32 tests, fake models only, no network
  results/                 what this rig produced, kept so the numbers can be re-read
```

## The protocol

`score(state, question, options)` returns exactly:

| field | meaning |
|---|---|
| `probabilities` | `{option_id: p}` — `{}` when the model cannot supply one |
| `choice` | one of `options`, exactly |
| `confidence` | `p(choice)`, or `None` — `None` means non-delegable, not "low" |
| `model_id` | written into every result row |
| `latency_ms` | measured, monotonic clock, never estimated |
| `cost_usd` | measured or list price; `0.0` for the rule scorer |

`preflight()` runs once before any case and may raise `ModelUnavailable` — the difference between
"this box cannot run the 4B" (an answer in milliseconds) and 83 timeouts (an answer in an hour).

Two failures, two behaviours: `ModelUnavailable` aborts the bake-off and **writes nothing**;
`ModelError` is one row with its error, graded wrong if a key exists (the paper's rule).

`coerce_answer` refuses rather than repairs: a probability of 1.7, a choice outside the option
set, or a probability for a non-option raises. Nothing is clamped into looking plausible.

## The exact request body (key placeheld)

`POST https://openrouter.ai/api/alpha/decisions`, one case per request — batching would hide
per-case latency, which is a column in the report.

```http
POST /api/alpha/decisions HTTP/1.1
Host: openrouter.ai
Authorization: Bearer $OPENROUTER_API_KEY      # redacted in every error path
Content-Type: application/json
```

```json
{
  "model": "typesafe/jev-1.14",
  "state": {
    "scores": {"a.md": 0.9, "b.md": 0.1},
    "state_digest": "abc123",
    "state_basis": ["unit.task", "unit.boundary", "boundary listing (12 files)"]
  },
  "questions": [{
    "id": "q1",
    "type": "Choice",
    "prompt": "Which evidence files should this unit's packet contain?",
    "options": [
      {"id": "a.md", "label": "a.md",
       "criteria": [{"id": "q1.opt0.0",
                     "statement": "Selecting this option correctly answers: Which evidence files should this unit's packet contain?",
                     "weight": 1.0}]},
      {"id": "b.md", "label": "b.md",
       "criteria": [{"id": "q1.opt1.0",
                     "statement": "Selecting this option correctly answers: Which evidence files should this unit's packet contain?",
                     "weight": 1.0}]}
    ],
    "require_probabilities": true,
    "single_answer": true
  }],
  "answer_format": {"probabilities": "all_options", "choice": "option_id"}
}
```

The key is read from `OPENROUTER_API_KEY` in the environment **only** — not an argument, not a
file. `Redactor` strips the literal key (plain, URL-encoded, JSON-escaped) and anything
token-shaped (`Bearer …`, `sk-…`) from every error and from stored raw responses.

**Unverified against the live service** — this environment has no key. `parse_response()` accepts
the four response shapes the spec and the public answer files use, so the first real call is a
small edit rather than a rewrite.

## The one command

```bash
OPENROUTER_API_KEY=<key> python -m _warehouse.tools.jev.bakeoff.runner \
  --cases _warehouse/tools/jev/bakeoff/cases/adb_cases.jsonl \
  --models typesafe,rule \
  --out _warehouse/tools/jev/bakeoff/results/bakeoff.jsonl
```

Report lands beside it as `bakeoff.report.json`. Add `--limit 200` for a cheap first pass.

## What runs today

```bash
python -m unittest _warehouse/tools/jev/bakeoff/tests/test_bakeoff.py      # 32 tests, ~1s
python -m _warehouse.tools.jev.bakeoff.cases.build_cases \
    --shadow _warehouse/tools/jev/shadow/shadow_evidence.jsonl \
    --adb _warehouse/tools/jev/bakeoff/data/adb/common_states \
    --out-dir _warehouse/tools/jev/bakeoff/cases
```

Measured on this box:

| run | result |
|---|---|
| 32 tests | `OK` |
| rule baseline, 75 answerable shadow cases | coverage `0.0`, accuracy `null`, ECE `null`, 0 errors, 0.02 ms/case, $0 — **agrees with JEV's recorded choice on 75/75**, in the planner's set 90.7% |
| `--models typesafe` without a key | `REFUSED: OPENROUTER_API_KEY is not set…`, no results file, no `.partial` |
| `--models local` | `REFUSED: … shortfall of 8.16 GB`, no results file |
| 200 ADB cases, synthetic oracle | accuracy `1.0`, ECE `0.1`, overconfidence `-0.1` — arithmetic checks out at 69 options/case |

## The local 4B shortfall (measured, not assumed)

```
CPU only (4 cores, 7.9 GB RAM, 0.79 GB available)
needs  8.95 GB  = 7.45 GB weights (4B x 2 bytes) + 1.5 GB runtime
shortfall 8.16 GB
missing packages: torch, transformers, safetensors
~3.2 tok/s estimated on CPU (not measured: no weights present)
```

`q4` would need 3.7 GB — still far above what is free, on 4 cores. AgentDecision-0.8B at q4 is
1.9 GB, the only local variant that could fit here after closing other applications.

## Findings from building the cases (these change what the bake-off can claim)

1. **No shadow record has an answer key, and none can be given one.** The corpus holds a
   unit-level outcome (`valid_artefact`) and the planner's actual set. Neither says a given file
   set was *correct*: the planner's set is what happened, JEV's set is the scorer's own output, so
   grading against either grades a model against itself. All 83 are `answer_key: null`, graded
   `false`, kept for agreement. Accuracy for this decision point does not exist yet — it needs
   decision-time grading, not a cleverer key.
2. **The corpus stored a state digest, not the state.** `ShadowRecord` keeps `state_digest` +
   `state_basis` (`delegation.py` §state). A state-conditioned model cannot honestly answer these
   cases; the rule scorer can, because its input is the recorded score table. So shadow cases
   measure the baseline and measure agreement — not an LLM's accuracy. Marked
   `state_complete: false` on every one.
3. **8 of the 83 records have zero options** — refusals where no candidate survived the gate. They
   are kept in the file, marked `answerable: false`, and skipped by the runner with ids in the
   report rather than scored as model errors.
4. **47 of the 83 records list duplicate option ids** (a file appears as both `selected` and an
   alternative). `dedupe_options` collapses them, merging `selected` and taking the best score;
   average unique options is 4.7, not the ~15 listed.
5. **Accuracy needs the public benchmark.** `adb_cases.jsonl` carries 3,939 keyed cases with
   `gold_aux.acceptable_tools` as a multi-accept key (`find_user` *and* `ask_user` can both be
   right), graded trimmed and case-insensitively — the benchmark's own rule.

## Reading the report

`accuracy` and `ECE` are over graded cases only; `coverage` is over all cases. Read
`comparison.with_probabilities` **before** `comparison.best_accuracy`: a model with coverage `0`
cannot be delegated to at any `tau_d`, however accurate it looks. `accuracy_at_coverage` is `null`
— not `0.0` — when a model delegated nothing gradeable, because the number does not exist.
