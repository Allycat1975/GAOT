# `gates/` — extracted kernel gate logic (W4)

Pure functions transcribed from the production kernel
`_warehouse/tools/gaot1/runner.py`, plus two test suites. The kernel is not edited:
`runner.py` remains the product and the characterisation suite proves this copy agrees
with it case by case.

| Function | Kernel source | Notes |
|---|---|---|
| `_normalise_entries` | `runner.py:129-150` | verbatim |
| `parse_licences` | `runner.py:119-126` | pure half of `load_licences` |
| `licence_gate` | `runner.py:153-172` | verbatim |
| `diff_snapshot` | `runner.py:193-201` | verbatim |
| `outside_boundary` | `runner.py:204-220` | verbatim; CWD requirement documented |
| `ignore_concurrent` | `runner.py:223-248` | root becomes a parameter |
| `budget_ok` | `runner.py:285-290` | predicate + measured/unmeasured; deliberately STRICTER |
| `completion_gate` | `runner.py:420-442` | verbatim, mutation included |
| `classify` | `runner.py:566-597` | verbatim |
| `output_contract_check` | `runner.py:600-616` | verbatim |

Additive, no kernel counterpart: `Spend` and `decode_cost_meter_check` (the cost
meter's measured/unmeasured model) and `budget_gate` (the `(ok, reason)` wrapper). The
kernel logs cost_meter's last line and returns a bare bool, so it has nothing to extract.

Not extracted: `snapshot` (filesystem walk, feeds `diff_snapshot`), `load_licences`
(subprocess + `SystemExit`; only its parse is here).

## Run

```
cd gaot-harness
python -m unittest discover -s gates/tests -t . -v
```

111 tests, ~6s. `test_gates.py` proves allow and deny per gate;
`test_characterisation.py` imports `runner.py` and asserts every gate returns exactly
what the kernel returns, message strings included.

## What the budget gate guarantees

`budget_ok(usage, window_limit)` returns `True` only when **all** of the following hold:

1. the spend is **measured** — `None`, unparseable text, an object, an empty receipt,
   a `Spend` with `measured=False`, NaN or ±inf are all refusals;
2. the measurement is **not a bool** — `True` is an `int` in Python and would otherwise
   read as one unit of spend;
3. the measurement is **not negative** — a negative reading is a broken meter, not
   headroom;
4. the limit is itself a usable, finite, non-negative number;
5. `usage <= window_limit`, equality included (cost_meter refuses only on `>`).

Stated as a sentence: **the breaker holds unless it has read a real spend from the meter
and that spend is at or under the limit; a system that cannot measure its spend does not
get to spend.** Zero passes when zero was *read*; zero does not pass when it is what an
absent data source prints.

The real window allowance is 33,311,814 × 0.80 = **26,649,451.2**, not the whole number
26,649,451 — the at-limit tests sit on the fractional limit (26,649,451.2 passes,
26,649,451.3 refuses), and `test_cost_meter_contract_is_still_the_one_modelled` re-derives
the constants from `cost_meter.py` so they cannot drift.

## Why "no telemetry" ≠ "zero spend"

Executed 2026-10-26 against the real meter, with its telemetry root pointed at an empty
directory (`USERPROFILE`/`HOME` overridden):

```
$ cost_meter.py check --hours 5 --share
BUDGET OK        0 / 26,649,451 units (0.0%) in last 5.0h      exit 0

$ cost_meter.py baseline --hours 5
No usage telemetry found.                                      exit 1
```

`check` sums `~/.claude/projects/**/*.jsonl`; with no root it iterates nothing, sums 0
and exits 0 — byte-identical to a run that genuinely spent nothing. `baseline` knows the
difference and says so. So `check`'s zero from a missing data source is **unmeasured**,
and `decode_cost_meter_check(..., telemetry_root_present=False)` encodes exactly that.
`test_real_meter_reports_ok_with_no_telemetry` runs the meter rather than trusting a stub.

## Known divergences (asserted, not hidden)

1. `budget_ok(usage, window_limit)` — the kernel takes a `log` callable and shells out to
   `cost_meter.py check --share`, returning `returncode == 0`. On a *measured* number the
   predicate is `usage <= window_limit`. The one deliberate difference: this copy also
   requires the spend to be measured, so it is **stricter, never more permissive**. The
   kernel admits unmeasured spend (see below); this refuses it. Asserted by
   `test_unmeasured_spend_is_refused_where_the_kernel_admits`, which fails if the kernel
   ever starts failing closed itself — at that point the note can be retired.
2. `ignore_concurrent(changed, ignore_globs, genesis_root)` — the kernel reads the module
   global `GENESIS_ROOT`; a pure module takes it as a parameter. Identical output when
   given the kernel's own root.
3. `parse_licences` has no audit-decode step, so it cannot raise `SystemExit` the way
   `load_licences` does on unparseable audit output. The harness service keeps that
   refusal at its own boundary.
4. `outside_boundary` is **not** CWD-independent, and never was. `Path.resolve()` anchors
   a *relative* path to the process working directory, so an absolute boundary compared
   against a relative change path flips verdict depending on where the process stands
   (executed in both directions by
   `test_mixed_absolute_and_relative_input_is_cwd_dependent`). Relative-vs-relative is
   stable because both sides shift together. It is documented rather than fixed: the
   kernel behaves identically
   (`test_cwd_dependence_is_the_kernels_not_the_extractions`) and anchoring relative
   input here would admit paths the product flags.
   **Contract: callers pass absolute paths.**

## Mutation-test note — corrected 2026-10-26

An earlier version of this file (and of `budget_ok`'s docstring) recorded the budget
fail-open as having "no kernel counterpart". **That was wrong.** The defect is in the
product:

`runner.py:285-290` returns `proc.returncode == 0`, and `cost_meter.py check` exits 0
while printing `BUDGET OK 0 / 26,649,451` when its telemetry root is missing. The kernel
therefore opens the breaker on a machine with no cost data. The extracted copy inherited
it; it did not invent it.

Why it survived the suite matters more than the error: the characterisation suite compares
the copy *against the kernel*, and on this input both sides said `True`. A defect shared
with the reference cannot be caught by equivalence testing — the oracle is wrong in the
same place. So budget guarantees are now asserted as control properties in `test_gates.py`,
independently of the kernel, and the one intentional divergence is pinned by
`test_unmeasured_spend_is_refused_where_the_kernel_admits` instead of being hidden.

Mutation evidence after the fix (`gates.py` mutated, suite re-run, file restored):

| mutation | result |
|---|---|
| restore the old `float(usage) <= float(limit)` body | 9 failures |
| drop the `Spend.measured` guard | 4 failures |
| treat a bool as a number | 2 failures |
| allow negative readings | 3 failures |
| drop the finiteness check | 1 failure |
| decoder ignores a missing telemetry root | 3 failures |

All six are killed. `test_zero_usage_passes` — which used to enshrine the fail-open — is
replaced by `test_measured_zero_passes` (a zero that was *read* passes) and
`test_unmeasured_zero_is_not_a_licence_to_spend` (a zero that was *printed by default*
does not).
