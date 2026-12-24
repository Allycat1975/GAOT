# COMMIT_PLAN — the ordered commits that would be made, and the gate they must pass

**Status: nothing here has been committed.** `git log` fails with *"your current branch 'main' does
not have any commits yet"*. The tree is staged and ready; the commits below are a proposal for
review, not a record.

This plan exists because of **PRD gate G11** (`docs/2026-10-26-gaot-harness-prd.md:276`):

> **G11 — Evidence at a commit** — every gate cites a commit SHA in a versioned repo.

and **G12** (`:277`): independent adversarial review of the diff before merge. PRD §11 (`:299-301`)
states the standing Guardian rule: *"Two adversarial critics review every diff before any commit."*
A gate is passed only by evidence produced at the declared commit, in the declared environment.

## The rule this plan is subject to

**No commit is made until an independent adversarial reviewer has passed it.** Each entry below is
a *candidate*. A reviewer approves an entry by naming its SHA and the evidence run against it; the
commit is then created by someone acting on that approval. Until that happens, every entry is
unreviewed text and the work remains unversioned — which is the honest state, not a defect to paper
over. An unreviewed commit would satisfy G11's letter (a SHA exists) while destroying its point
(that the SHA is trustworthy).

Also binding: no remote is configured, nothing is pushed, and no commit is created by the agent that
produced this plan — a plan cannot be its own approval.

Test counts in the `Evidence:` lines are as each component's README records them at the time of
writing, **not** re-run during planning. They are the expected shape of a green run, not a result
claimed here; the reviewer's own run at the commit is the evidence, which is the whole point of G11.

## Preflight state at the time of writing

| Fact | Value |
|---|---|
| Repository | `C:\Users\Laurien\Downloads\genesis_holdings\gaot-harness` (`.git` inside the harness only) |
| Branch | `main` (`git init -b main`) |
| Files staged | 49, as of 2026-10-26 22:05 SAST (see `git status --porcelain`) |
| Commits | 0 |
| Remote | none configured |

**The working tree was still being written while this plan was made.** Across the planning pass,
`service/idempotency.py`, `service/runlock.py`, `service/lifecycle.py`, the two `patches/` files and
three service test/fixture files appeared, and `service/config.py`, `service/escalations.py` and
`contract/verify_run_v2.py` changed underneath an already-staged snapshot. The count above is a
timestamp, not a property of the tree. A reviewer must re-run `git status --porcelain` and diff it
against this table before approving entry 1, and must treat anything that moved after 22:05 SAST as
unreviewed. The check is mechanical: extract the backticked paths from the table and compare to
`git diff --cached --name-only`; a difference means churn, not a typo.

## Order, and why it is this order

The sequence freezes the thing everything else is defined against, then adds components in
dependency order (each later commit imports or exercises code an earlier commit introduced), then
lands the service last because it is the surface that *calls* all of them — reviewing it before its
callees are frozen would review call sites of code still in motion.

| # | Commit message | Files |
|---|---|---|
| 1 | `chore(contract): freeze the kernel interface and the repository baseline` | `.gitignore`, `var/.gitkeep`, `COMMIT_PLAN.md`, `tests/test_kernel_interface.py` |
| 2 | `feat(gates): extract kernel gate logic as pure, characterisation-tested functions` | `gates/__init__.py`, `gates/gates.py`, `gates/README.md`, `gates/tests/__init__.py`, `gates/tests/test_gates.py`, `gates/tests/test_characterisation.py` |
| 3 | `test(patches): record kernel defect 001 as a knowingly-failing test` | `patches/test_kernel_defect_001.py`, `patches/kernel-defects-2026-10-26.diff` |
| 4 | `feat(contract): declare the thirteen-artefact run contract and its verifier` | `contract/run_contract.json`, `contract/verify_run_v2.py`, `contract/tests/test_verify_run_v2.py` |
| 5 | `feat(adapter): Mycelium adapter with a cited command inventory` | `adapter/inventory.md`, `adapter/mycelium_adapter.py`, `adapter/test_mycelium_adapter.py` |
| 6 | `feat(benchmark): per-role scorer plus the recorded benchmark evidence` | `benchmark/README.md`, `benchmark/benchmark_v2.py`, `benchmark/test_benchmark_v2.py`, `benchmark/out/per_role_benchmark.json`, `benchmark/out/per_role_benchmark.md`, `benchmark/out/REVIEW_FINDINGS.md` |
| 7 | `feat(harness): one-command gate — make.py, declared suites, suite runner` | `make.py`, `Makefile`, `tests/run_all.py`, `tests/_suite_runner.py`, `README.md` |
| 8 | `feat(service): HTTP service surface over the unedited kernel` | `service/README.md`, `service/__init__.py`, `service/__main__.py`, `service/admission.py`, `service/app.py`, `service/config.py`, `service/escalations.py`, `service/idempotency.py`, `service/kernel.py`, `service/ledger.py`, `service/lifecycle.py`, `service/requirements.txt`, `service/runlock.py`, `service/runs.py`, `service/tests/__init__.py`, `service/tests/support.py`, `service/tests/test_api.py`, `service/tests/test_ledger.py`, `service/tests/escalation_fixtures.py`, `service/tests/test_escalation_flow.py` |

### 1 — kernel-contract freeze (baseline)

The interface pin comes first because every later commit's claim is *relative to it*: the gate
callables, CLI verbs, manifest entry shape and outcome vocabulary that `gates/`, `contract/`,
`benchmark/` and `service/` all key on. Committing an extractor before the thing it must agree with
is pinned leaves no commit to cite when the two disagree. `.gitignore` and `var/.gitkeep` ride along
because ignore rules must exist before the first file is added — otherwise the first commit is the
one that accidentally contains `__pycache__`.

Evidence: `python -m unittest tests.test_kernel_interface -v`

### 2 — pure gate extraction

Second because it is the only component transcribed *from* the frozen interface rather than built
on it: `gates/gates.py` is a pure copy of `runner.py` gates, and `test_characterisation.py` asserts
copy-and-kernel agree case by case, message strings included. Landing it before any consumer means
the consumers are written against gates already proven to match the kernel.

Evidence: `python -m unittest discover -s gates/tests -t . -v` (93 tests)

### 3 — recorded kernel defect (a red test, committed on purpose)

Third because it asserts `classify` semantics that entry 2's extracted copy must share, so it can be
reviewed against the extraction while that is the newest thing in the tree. It is **expected to
fail**: three of its five tests are red against the current kernel until
`patches/kernel-defects-2026-10-26.diff` is applied with Guardian authorisation. It lives in
`patches/` rather than `gates/tests/` because `tests/run_all.py` does not declare `patches/` (no
`patches` entry in `declared_groups()`, `run_all.py:97-126`), so a deliberately red test cannot be
misread as a broken extraction.

**Blocker on this entry as it stands:** the test's docstring cites
`docs/GAOT_KERNEL_DEFECTS_2026-10-26.md`, which exists on disk but **outside this repository**
(`../docs/`, in the unversioned parent) — the same outside-repo citation gap recorded at the end of
this plan for the kernel. The patch itself (`patches/kernel-defects-2026-10-26.diff`) is now in the
tree and committed here, so the defect is reproducible from this repo; the prose record it points at
is not. The reviewer should either accept the doc as external context cited by path and date, or
require a copy under `patches/` so the citation resolves inside the repo.

Evidence: `python patches/test_kernel_defect_001.py` — **observed 2026-10-26 22:08 SAST: `Ran 5 tests`,
`FAILED (failures=15)`, exit 1.** Fifteen records across five test methods because the assertions run
in loops/subTests. The file's own docstring predicts *"3 failures, 2 passes"*, which does not match
what the file does today — so the docstring is stale and should be corrected in this commit, since a
reviewer running it will otherwise read a correct red as a wrong one. Red is the expected state; the
count is what needs fixing.

### 4 — run contract and verifier

Fourth: the contract document names the thirteen artefacts and fixes the outcome vocabulary, and the
verifier reads it. Both are consumed by the service (which writes runs) and the benchmark (which
reads them), so they must exist before either.

Evidence: `python -m unittest discover -s contract/tests -t . -v` (14 tests)

### 5 — adapter

Fifth: the adapter talks to canonical Mycelium and depends on the contract's artefact shapes and
the kernel's outcome vocabulary, both now frozen. `inventory.md` is committed *with* the code
because the code's claim to correctness rests on the cited inventory — separating them would let the
implementation drift from the citations that justify it.

Evidence: `python -m unittest discover -s adapter -t . -v` (25 tests)

### 6 — benchmark

Sixth: the scorer reads artefacts produced by the contract and keyed by the kernel's outcomes, so it
follows both. The recorded outputs in `benchmark/out/` are committed as **evidence** — they are the
G8 per-role record — and are the reason `.gitignore` ignores `out/*.tmp` but not `out/*.json`.

Evidence: `python -m unittest discover -s benchmark -t . -v` (23 tests)

### 7 — the gate runner itself

Seventh, deliberately after the suites it runs: `tests/run_all.py` declares seven components and
treats a missing or empty one as **failure**, so it can only be introduced once the components exist.
This commit is where `python make.py verify` first has a tree that can be green.

Evidence: `python make.py verify`

### 8 — service surface (last)

Last because it is the integration surface: it imports the kernel adapter, calls the gates, writes
runs the verifier reads, and exposes the ledger the benchmark scores. It is also the component a
reviewer can only judge in the presence of everything it calls — and the one still being written when
this plan was made. Its suite spawns real processes on real ports, so it is the slowest and the most
environment-sensitive; landing it last keeps every earlier commit's evidence cheap to reproduce.

Evidence: `python -m unittest discover -s service -t . -v`, then `python make.py verify`

## Two things a reviewer must rule on before entry 1 is committed

**1. Intermediate commits cannot be `make verify`-green, and the plan does not pretend otherwise.**
`tests/run_all.py:97-126` declares six harness components plus the kernel suites and marks a missing
directory `MISSING` (exit 2). Therefore only the tree at entry 8 passes `make verify`. Each earlier
entry cites its own suite run instead. If the reviewer requires every commit to be green under
`make verify`, the order must change: `tests/run_all.py` and its declarations would land first with
per-component opt-in, and the `MISSING`-is-failure rule would have to be reconsidered — which is a
behaviour change to the gate, not a reordering, and should be decided explicitly rather than
smuggled in.

**2. This order ends with the service; PRD §11 puts it second.** §11 gives the integration order
`W4 → W1 → W2 → W3 → W7 → W8`. This plan is `W8-baseline → W4 → patches → W3 → W2 → W7 → W8 → W1`.
The deviation is deliberate (service-last rationale above) but it *is* a deviation from a written
ordering, so it needs the reviewer's explicit acceptance. If §11 governs commit order and not merely
merge order, then entry 8 must move to position 2 and the service suite's evidence becomes
contingent on suites that do not yet exist at that point.

## Known limitation this repo cannot fix — relevant to G11 itself

`tests/test_kernel_interface.py:22-24` and `gates/tests/test_characterisation.py:40` resolve the
kernel at `../_warehouse/tools/gaot1/runner.py` — **outside this repository**, inside a parent
directory that is not a git repository. So after entry 1, a gate can cite the harness SHA but
cannot cite the kernel SHA it was tested against. G11 is satisfied for the harness and remains
**open for the kernel**: either the kernel gets its own repo and the gate receipt records both SHAs,
or the characterisation evidence records `runner.py`'s content hash alongside the harness SHA. The
second is cheap and should be preferred until the kernel is versioned; it is recorded here because a
gate that cites one SHA while depending on an unversioned file is exactly the gap G11 was added to
close (PRD E7, `:324`).

## Deliberately not in any commit

Ignored by `.gitignore`, and none of it is evidence: `__pycache__/`, `*.pyc`, `.venv/`, `.env*`,
`.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, coverage output, `*.tmp` / `out/*.tmp`,
`.hermes-tmp.*` atomic-write temp files, `verification-report.json`, `.runtime/`, `.runs/`,
`/var/logs/`, and the whole of `var/` (the service state directory holding job records, manifest
copies, receipts and the keys requests are deduped on) except `var/.gitkeep`. Kernel run evidence
under `_warehouse/tools/gaot1/runs/` is outside this repository and is neither ignored nor deleted by
anything here.
