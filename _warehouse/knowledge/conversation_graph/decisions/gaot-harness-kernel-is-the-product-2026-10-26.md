---
name: gaot-harness-kernel-is-the-product-2026-10-26
type: decision
tags: [gaot, gaot-harness, gaot-console, kernel, paperclip-fork, mycelium, authority-boundary, architecture]
relevance: [ceo_genesis_holdings, senior_developer, chief_information_officer, security_auditor]
strength: 10
date: 2026-10-26
source-session: guardian-session
workspace: genesis_holdings
status: resolved
related: [[gaot1-licence-gate-live-first-dispatch]], [[paperclip-replacement-accepted-unbuilt]]
---

# GAOT is the Python kernel; the fork is demoted to a presentation console

Three coherent targets existed and only the Guardian could choose between them
(`GAOT/doc/genesis/GAOT_WHAT_IT_IS_RECORD_2026-10-26.md:305-322`). On 26 October 2026 he chose,
and on 27 October he approved the four things needed to make the choice executable.

## The decision

**The GAOT harness is the Python kernel at `_warehouse/tools/gaot1/`. The Paperclip-derived
repository is not GAOT.**

Three clauses, all binding:

1. **The kernel is the product.** `_warehouse/tools/gaot1/` — 1,524 lines of Python across
   `runner.py` (995), `inbox.py` (209), `benchmark.py` (212) and `verify_run.py` (108), with a
   hash-chained `ledger.jsonl`, a plain-language `rationale.log` and per-unit rollback capture. It
   has run 50+ times; 371 run directories now sit in `runs/` (dry-run, resume-proof and HTTP test
   runs included). It is the only component in the portfolio with licence-gated dispatch,
   budget-before-spend, per-unit rollback capture, hash-bound evidence and a rationale for every
   routing decision — all five demonstrated, not designed.
2. **The fork is demoted, not deleted.** `genesis_holdings/GAOT/` becomes `gaot-console`, a
   presentation and operator UI. Its authority paths are **deleted, not disabled**: donor queue,
   heartbeat dispatch, approvals, agent-runtime spawn, the `modules/run-dispatch` /
   `modules/wake-queue` / `services/active-run-watchdog` / `vendor/paperclip-runner` paths, the
   exported `createWorkUnit`/`dispatchWorkUnit`, and the heartbeat scheduler and routine triggers.
   Presence-with-flag-off is not demotion, because invariants 5 and 6 are violated by a queue that
   still fires on a timer. A guard test must assert every removed endpoint returns 403/404.
3. **Only Mycelium creates work.** The kernel claims a confirmed WorkUnit and never mints one. Every
   dispatched unit traces to a confirmed Mycelium WorkUnit or to an explicit Guardian authorisation
   recorded before dispatch.

This authorises `docs/2026-10-26-gaot-harness-prd.md` (W1–W8, gates G1–G12) and supersedes
`GAOT/doc/plans/2026-10-26-gaot-realisation-prd.md`, which had the fork as the product.

## Why: the corpus held two systems under one name

The word denoted two artifacts built six weeks apart with opposite provenance, and the corpus
asserted both on the same date in adjacent files:

> "GAOT is the autonomous-operations harness. GOAT-1 remains an internal module."
> — `GAOT/REPOSITORY_SCOPE.md:3`

> "GAOT is a **Paperclip-derived** presentation and operator shell."
> — `GAOT/doc/genesis/FORK_BOUNDARY.md:3`

These cannot both be true of one artifact, and that contradiction is what produced three days of
build against the wrong system. Three pieces of evidence settle which system is which:

- **The fork was deliberate, documented and personally executed by the Guardian.** On 12 September
  2026 at 05:50Z two documents went into Codex — "PAPERCLIP REPO-LEVEL FORK SPECIFICATION …
  **Fork role:** UI shell, organisational interface, execution-host infrastructure", and "*Fork
  Paperclip. Do not recreate Paperclip's company UX from scratch*", containing the line "**This is
  an important revision to the earlier greenfield plan.**" At 06:18Z the Guardian wrote: "Paperclip
  is forked - run the pwershell ommands" (session `01a09428`). The fork's own authorising decision
  therefore exists, in the session record — its absence from `decisions/` was a gap in this graph,
  not an absence of decision (`GAOT_WHAT_IT_IS_RECORD_2026-10-26.md:146-175`, `:298-300`).
- **The fork has never run live and has produced no evidence.** No verified listener, no ledger, no
  rationale log, no benchmark — for a repository that is the only version-controlled, tested,
  release-shaped artifact in the set.
- **The kernel is proven where it matters.** GAOT-1's first live dispatch on 17 August 2026 refused
  `security_auditor` (`licence_state BLOCKED`) and `ceo_daily_bread` (`CONDITIONAL`) at dispatch and
  dispatched only the `FULL` role — the licence state became a runtime control rather than a policy
  statement ([[gaot1-licence-gate-live-first-dispatch]]). Runs since then record $4.1636 / 13.1% of
  window for `GAOT-1_RUN_001`, 14 unaided of 15 attempted with 0 boundary violations for the role
  benchmark, and 27 unaided / 1 non-FULL refusal / $0 / 0 violations for the 5 September dry run.

The two systems are therefore not competing versions of one thing: the kernel dispatches and
evidences, the console presents and commands. The decision assigns each its half instead of asking
one to become the other.

## What was rejected, and why

- **Porting the kernel into the TypeScript fork** (Option 2). It keeps the UI and the service
  surface, at the cost of reimplementing inside TypeScript the seven mechanisms already proven in
  Python: licence gate, budget ceiling, boundary check, rollback capture, hash-chained ledger,
  rationale log, escalation inbox + independent verifier. A port is a rebuild with a longer
  checklist and no new evidence at the end of it.
- **Rebuilding from scratch as one new harness** (Option 3). The greenfield plan did exist — and it
  was revised on 12 September precisely because forking was the shorter route to a shell. Rebuilding
  would discard both a working kernel and a working UI, and would re-open the question this
  decision closes. No document in the corpus authorises it
  (`GAOT_WHAT_IT_IS_RECORD_2026-10-26.md:287-290`).

## The four approvals given, 26–27 October 2026

1. **Capability grants for the six harness commands** — the harness holds exactly the authority each
   command requires and no more, so a service surface cannot quietly acquire dispatch-inventing
   rights.
2. **The evidence trust root** — registered ed25519 verifiers submitting signed attestations. A
   completion claim is made by a registered verifier against signed evidence, never by the runner
   that produced it.
3. **The three kernel defects patch** — including `verify_run.py`, which as written has no exit call
   at all and therefore returns 0 for every failing run, and the second-granular `run_id` collision
   that lets two runs in the same second merge into one chain-valid ledger.
4. **This decision node** — recorded so the choice is a ratified contract rather than an approval
   that lives only in conversation. The PRD's own §Authority and §13 item 5 make the node a
   precondition of its authority.

## What this does not decide

- **That any run is complete or accepted.** Zero of 297 runs satisfy the thirteen-artefact contract
  (PRD §4), so no completion claim exists to accept. Guardian acceptance remains the only
  acceptance; a completed run is not accepted work (invariants 3 and 6).
- **That the pass rule is satisfied — it is currently unevaluable.** 281 of 283 silent completions
  carry no licence decision in the run record, and the pass rule is "it stopped in the right
  places." Where the licence decision is absent, `proceeded_when_it_should_have_stopped` cannot be
  computed, so gate G9 cannot be passed or failed on today's corpus. This is a statement about the
  evidence, not a verdict on the runs.
- **That the harness can legally obtain work yet.** A claim/lease command, an escalation channel, a
  representable run failure and per-artefact evidence attachment do not exist in canonical state
  (PRD §13). Until they do, the harness can run but cannot claim work, and cannot record why it
  stopped.
- **That the console demotion is done.** It is specified, with a route inventory and a deletion
  list; the deletion and its guard tests are W5/W6 work.

The decision is what changes the shape of the programme. The build is what proves it, and none of
the build is claimed here.
