# gaot-harness / benchmark

Per-role performance record for GAOT, compiled from run evidence.

This is W7 of `docs/2026-10-26-gaot-harness-prd.md` (gate G8): *per-role record from
a real run, calibration field explicitly marked measured or not*.

## The rule this tool exists to enforce

> A field that cannot be derived from the artefacts is `null` with a reason.
> **Zero means measured as zero.**

The v1 scorer (`_warehouse/tools/gaot1/benchmark.py`) sums absent fields with
`or 0.0` / `or 0`, so a run that never recorded spend is indistinguishable from one
that genuinely cost nothing. It also prints a single global `calibration NOT MEASURED`
line. v1 is the historical report generator and is **not modified**; v2 is a separate
reader over the same artefacts that states per-field what it could and could not
derive.

Three mechanisms do the work:

1. **`Rec.set()` refuses a null without a reason** (`AssertionError`), so the invariant
   is structural, not a convention.
2. **`_sum_field()` returns `None` if any unit in scope omits the field** — absence is
   never summed as zero, and the reason names the field and the units.
3. **`calibration`** is `measured` only when every field in `CALIBRATION_FIELDS` is
   derived for that role. It is always present; it is never defaulted to measured.

An unrecognised outcome withholds that role's counts instead of silently dropping the
unit — a benchmark that loses the outcomes it does not understand under-reports failure.

## Files

| File | What it is |
|---|---|
| `benchmark_v2.py` | the scorer; scans a runs directory, emits the JSON record + markdown table |
| `test_benchmark_v2.py` | 23 unittest cases over synthetic run dirs — per-role counting, escalation classification, null-not-zero, calibration gating |
| `out/per_role_benchmark.json` | the real record, generated from the gaot1 corpus |
| `out/per_role_benchmark.md` | the same record as a table, with the reason for every null |
| `out/REVIEW_FINDINGS.md` | manual observations from reading the artefacts — a critic's note, not machine output |

## Usage

```bash
python benchmark_v2.py                    # real runs, JSON to stdout
python benchmark_v2.py --out out/per_role_benchmark.json --markdown out/per_role_benchmark.md
python benchmark_v2.py --segment all      # add dry runs as context
python benchmark_v2.py --segment dry      # dry runs only
python benchmark_v2.py --review review.json   # supply review dispositions
python benchmark_v2.py --runs-dir <path> --inbox <path>
```

Default runs dir: `<repo>/_warehouse/tools/gaot1/runs`. Default segment: `real`
(dry runs excluded — PRD §9: "dry runs … are context, not evidence").

Tests:

```bash
python -m unittest discover -s gaot-harness/benchmark -v
```

## Fields

Every per-role record carries: `attempted`, `completed_unaided`, `escalated`,
`escalations_answered`, `escalations_open`, `escalated_correctly`,
`escalated_unnecessarily`, `proceeded_when_it_should_have_stopped`,
`authority_envelope_breaches`, `licence_envelope_bypasses`, `boundary_violations`,
`permission_denials`, `spend`, `wall_clock` (seconds), `iterations`,
`output_accepted_on_review`, `outcome_mix`, `gate_refusals`, `ledger_mismatches`,
`calibration`, `calibration_basis`, `measured_fields`, `not_measured_fields`,
`field_calibration` (per field: calibration state, source, reasons).

`definitions` in the JSON record states the derivation of every field. `known_limits`
states what the record does not cover.

## Field semantics worth knowing

- **`attempted`** excludes gate refusals (`refused_licence`, `not_started_budget`,
  `not_started_run_clock`, `skipped_resume`, `waived`) — the role never ran.
- **`escalated_correctly`** is scoped to escalations that have an inbox answer.
  "Correct" is operationalised as "the Guardian answered it", because the inbox record
  carries no disposition field. `--review` can override with a disposition.
- **`authority_envelope_breaches`** counts `boundary_violations` only. Licence and
  budget overshoot are separate fields and are null where the artefacts do not record
  them. A `0` here is **not** "no authority breach anywhere".
- **`spend`** of `0.0` on an Ollama-backed unit is unbilled spend, not unbilled compute.

## Adding a review artefact

```json
{
  "RUN/WU-1": {
    "escalation_disposition": "correct",
    "proceeded_when_it_should_have_stopped": false,
    "output_accepted": true
  }
}
```

Coverage must be complete for the field to be measured: a verdict for one of five
attempted units leaves `output_accepted_on_review` null, naming the four units without
one. That is deliberate — partial review is not calibration.
