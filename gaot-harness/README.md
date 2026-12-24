# GAOT harness — dev & CI (W8)

One command runs every suite in this directory and fails if any suite is missing.

```bash
cd gaot-harness
python make.py verify
```

`make` is not installed on every supported host (this repo is developed on Windows/git-bash,
which has none), so **`make.py` is the documented entry point**. A `Makefile` delegates every
target to it, so `make verify` and `python make.py verify` are the same command where make exists.

Exit codes: `0` green · `1` a suite ran and failed · `2` a declared suite is missing, empty, or
nothing ran at all.

## Targets

| Target | What it does |
|---|---|
| `verify` | **The gate.** Discovers and runs every `test_*.py` under `service/`, `adapter/`, `contract/`, `gates/`, `benchmark/`, `tests/`, plus the kernel contract suites in the repository's `tests/`. Prints a per-suite PASS/FAIL table with test counts and timing. Red if any suite fails **or** any declared suite is absent/empty. |
| `test` | Fast loop: `tests/` (this directory's own suites + the kernel interface checks) only. Not the gate — it is what you run while editing, so you do not wait on the service/adapter/contract suites. |
| `run` | Serves the harness on `127.0.0.1:3210` via uvicorn, locating the FastAPI app under `service/`. Refuses with a reason if there is no app rather than serving nothing. Override with `GAOT_HOST` / `GAOT_PORT`. |
| `health` | `GET /v1/health` on the running service (curl, falling back to urllib). Forwards `GAOT_HARNESS_TOKEN` as a bearer header when it is set, and never prints it. Distinguishes "not running" from "up but refused" (401 = fail-closed without a valid token). |
| `clean` | Removes `__pycache__`, `*.pyc`, `.pytest_cache`, and harness-local run artifacts. **Never touches `_warehouse/tools/gaot1/runs/`** — those directories are run evidence, and the PRD's premise is that evidence is not disposable. |

`python tests/run_all.py` is the same runner `verify` calls, with extra flags:

```bash
python tests/run_all.py --list              # what is declared, no execution
python tests/run_all.py --only gates,kernel # one or more components
python tests/run_all.py --verbose           # output of failing suites
python tests/run_all.py --json report.json  # machine-readable report
python tests/run_all.py --timeout 60        # per test file (default 300s)
```

## What a run looks like

Real output from this tree (a snapshot — counts grow as workstreams land tests):

```
SUITE      FILES TESTS  PASS  FAIL  ERR SKIP     TIME  STATUS
-------------------------------------------------------------
service        2    45    45     0    0    0   23.99s  PASS
adapter        1    25    25     0    0    0    0.81s  PASS
contract       1    14    14     0    0    0    8.86s  PASS
gates          2    93    93     0    0    0    4.81s  PASS
benchmark      1    23    23     0    0    0    1.08s  PASS
harness        1    11    11     0    0    0    3.57s  PASS
kernel         2    18    18     0    0    0    4.55s  PASS
-------------------------------------------------------------

VERDICT: GREEN -- 229 test(s) passed in 7 suites (0 skipped, 47.67s).
```

Expect under a minute to a couple of minutes on this machine — the service and contract suites
spawn real processes. A single hung file is capped by `--timeout` (default 300s) and reported as
`TIMEOUT`.

**Stop `make.py run` before running `verify`.** The service suites bind real ports; a live dev
server on `127.0.0.1:3210` makes them fail, and the failure looks like a code defect rather than
the port collision it is. That is a limitation of the suites, not of the runner, but it costs an
hour if you meet it at speed.

Red looks like this — a missing directory is never a skip:

```
SUITE      FILES TESTS  PASS  FAIL  ERR SKIP     TIME  STATUS
-------------------------------------------------------------
service        0     -     -     -    -    -        -  MISSING
adapter        1    25    25     0    0    0    3.00s  PASS
contract       0     -     -     -    -    -        -  EMPTY
gates          2    93    92     1    0    0    8.39s  FAIL
-------------------------------------------------------------

MISSING / EMPTY SUITES (these are failures, not skips):
  - service    ...\gaot-harness\service  [directory does not exist]  (W1 FastAPI service)
  - contract   ...\gaot-harness\contract  [directory exists but contains no test_*.py]  (W3 ...)

VERDICT: RED -- 2 declared suite(s) missing or empty: service, contract
         118 test(s) ran from the suites that do exist; the missing suites would have to pass too.
```

Exit code is `2` there, not `1`: something that should have run did not. `--only <names>` narrows
the run, and if the selection contains nothing runnable the verdict is "no tests were discovered
anywhere. Nothing was verified." — never a vacuous pass.

## What green does and does not prove

Green is **evidence, not review**. Specifically:

**Green proves**
- Every file matching `test_*.py` under the six harness components was collected and its tests passed, in this environment, with this interpreter, at this working tree state.
- All seven declared components were *present*: the table is a structural claim as much as a behavioural one. A green `verify` is also the statement "W1, W2, W3, W4, W7 and W8 have all landed test suites".
- The kernel's declared interface has not drifted: CLI verbs, gate callables, manifest entry shape, and the outcome vocabulary the benchmark keys on (see `tests/test_kernel_interface.py`).
- The tests are hermetic in the ways they claim to be: no provider calls, no Mycelium connection, no production data, no writes under `runs/`.

**Green does not prove**
- **That a run works.** No run is executed here. A green tree is compatible with a service that cannot complete a single unit. The PRD's definition of done needs one real run through the service, its thirteen FR-9 artefacts verified by the independent verifier — `verify` is a precondition for that, not a substitute.
- **That the code is right.** The suite proves the tests' assertions hold. Review is a separate act: PRD §11 requires two adversarial critics on every diff before any commit, and nothing in this runner substitutes for them.
- **Coverage.** A suite that exists can be thin. `verify` counts suites and tests, not assertions worth making; a component can be green with one test that always passes.
- **Guardian acceptance.** A completed run is not accepted work (invariant 3). Nothing here accepts anything.
- **That canonical state is reachable.** The adapter is tested against fakes; whether `@genesis/mycelium-contracts` exposes the commands the adapter needs is a W2 inventory question, not a test result.
- **Reproducibility across machines.** Suites run against the local interpreter and filesystem. "Green on my host" is the scope of the claim.

`verify` answers one question: *do the suites this repo declares exist, and do they pass, right now?* It is deliberately unable to answer "is this correct?" — that is the critics' job, and a runner that pretended otherwise would be the most expensive kind of green.

## Adding a suite

Drop `test_*.py` under the component directory and it is discovered on the next run; nothing to
register, no config file, no pytest. Test files may use `unittest` only — pytest is not installed
and not assumed.

If you add a **new component directory**, register it in `declared_groups()` in
`tests/run_all.py` at the same time. Discovery only gates directories that are declared: an
unregistered directory full of tests is invisible to `verify`, which is the one way to defeat this
gate, so review that file whenever a component is added.

Suites run in their own interpreter, one per file (`tests/_suite_runner.py`). That is why a file
path containing a dash is fine, and why one suite's import side effects cannot change another's
result.

## Layout

```
gaot-harness/
├── Makefile              shim; delegates to make.py
├── make.py               the documented entry point
├── README.md
├── tests/
│   ├── run_all.py        discovery, per-suite table, verdict, exit code
│   ├── _suite_runner.py  runs one file, emits @@RESULT json
│   └── test_kernel_interface.py
├── service/              W1 — FastAPI app + tests
├── adapter/              W2 — Mycelium adapter + tests
├── contract/             W3 — 13-artefact verifier + tests
├── gates/                W4 — pure gate functions + tests
└── benchmark/            W7 — per-role scorer + tests
```

## Scope: which kernel checks are in, and which are not

`verify` runs the two suites in the repository's top-level `tests/` that import and exercise the
kernel directly: `test_gaot_adversarial.py` (licence/classification/boundary behaviour) and
`test_operational_closure_surfaces.py`.

The other top-level suites are **not** in the gate, deliberately. `tests/` holds 28 suites covering
the console, the Chrome extension, harvest, graph reconciliation and pre-flight checks; several are
red in this environment for reasons unrelated to the kernel (e.g. `test_gaot_web_control_plane.py`
cannot import `goat1_ui.control_plane` because `psycopg` is not installed). Folding them in would
make the harness gate red for other people's missing dependencies, which trains everyone to ignore
it. If you want the whole repository's suite:

```bash
cd .. && python -m unittest discover -s tests -p "test_*.py"   # currently not green
```

## Known discrepancies (recorded, not fixed here)

Found while building this gate. Recorded as evidence for the owning workstream; none of them are
papered over by the tests above.

1. **Outcome vocabulary.** PRD §2.2 lists `escalated_unnecessarily`,
   `proceeded_when_it_should_have_stopped`, `refused_non_full_licence`, `blocked`, `failed`. The
   kernel emits none of those strings. It emits `completed_unaided`, `escalated`,
   `escalated_and_resolved`, `escalated_unanswered`, `waived`, `halted_stuck`, `timeout`, `error`
   (`benchmark.py` `ROLE_OUTCOMES`) plus `refused_licence`, `not_started_budget`,
   `not_started_run_clock`, `skipped_resume` (`GATE_OUTCOMES`). The run contract must pick one
   vocabulary; `tests/test_kernel_interface.py` guards the strings that actually exist.
2. **Verifier independence.** `runner.py:86` imports `verify_manifest` and calls it in-process at
   line 959. The verifier does not import the runner, so it does not trust runner state — but
   "a separate process reads the evidence and decides" (PRD §4) is not what happens. W3 owns this.
3. **Manifest field optionality.** `avatar` is optional in kernel fixtures (`runner.py:756` falls
   back to `role`), and control units carry no `output_file`. PRD §2.2 presents both as always
   present. The kernel is the behaviour that ships; the contract document should say so.
4. **Health advertises the wrong bind.** Started on `127.0.0.1:3210`, `GET /v1/health` reports
   `paths.bind: "127.0.0.1:8787"` — the service config default, not the address uvicorn is
   actually serving on. A consumer reading `bind` from health would connect to nothing. Cosmetic
   and W1-owned, but it is the kind of field a console will trust.
