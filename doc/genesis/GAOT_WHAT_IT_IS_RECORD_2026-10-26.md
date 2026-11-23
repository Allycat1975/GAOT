# What GAOT actually is — the written record

**Issued:** 26 October 2026
**Method:** read-only extraction from the conversation graph (`_warehouse/knowledge/`), the decision and
lesson record, the codex/Claude session logs, the GAOT-1 programme documents and boards, and the
`GAOT/` repository's own governing files. Every claim carries `file:line`. Nothing here is inferred
from a file name, and no claim is a completion claim.

**Status:** this document records what the record says. It does not decide anything. §9 lists the one
decision that is the Guardian's to make.

---

## 1. The finding that governs everything else

**The name "GAOT" denotes two different systems, built six weeks apart, with opposite provenance.**

| | System A — the harness | System B — the Command Center |
|---|---|---|
| Where | `_warehouse/tools/gaot1/` | `genesis_holdings/GAOT/` |
| When | 15 Aug 2026 → | 12 Sep 2026 → |
| Language | Python, 1,524 LOC | TypeScript, pnpm monorepo |
| Provenance | **Zero donor content** | **Paperclip fork**, 4,456 donor commits |
| What it does | dispatches WorkUnits to licensed roles; gates, budgets, records, escalates | presents projections, holds operator UI, serves `:3100` |
| Has it run? | **Yes — 50 run directories** | No verified live listener |
| Evidence | hash-chained `ledger.jsonl`, `rationale.log`, RLM evidence, benchmark | none produced |

My own audit reached this and then failed to act on it:

> "**The defect this audit found first: the name denotes four different artifacts.**"
> — `GAOT_INTENT_VS_BUILD_AUDIT_2026-10-26.md:65`

> "D1 is true of the kernel. D2/D3 are true of the fork. D5 is true of `goat1_ui`. Only the fork is
> version-controlled, tested and release-shaped; only the kernel and console have ever run."
> — ibid. `:74-75`

Both positions in the argument are therefore half-right, and the corpus asserts both **on the same
date, in adjacent files**:

> "GAOT is the autonomous-operations harness. GOAT-1 remains an internal module."
> — `REPOSITORY_SCOPE.md:3`

> "GAOT is a **Paperclip-derived** presentation and operator shell."
> — `doc/genesis/FORK_BOUNDARY.md:3`

These cannot both be true of one artifact.

---

## 2. System A — the harness that actually ran

### 2.1 Components

| File | Lines | Function |
|---|---|---|
| `runner.py` | 995 | dispatch loop: licence gate → budget → routing → rollback capture → dispatch → ledger |
| `inbox.py` | 209 | escalation inbox (P5) |
| `benchmark.py` | 212 | per-role scoring |
| `verify_run.py` | 108 | independent ledger verification |
| `workunits*.json` | 8–14 unit manifests | the declared work |

Total 1,524 lines of Python. No Paperclip import, dependency or reference.

### 2.2 What a run emits

From `runs/codex-gaot1-live-20261022/` — a real, completed run directory:

- `ledger.jsonl` — hash-chained: `{seq, kind, payload, prev_hash, entry_hash, ts_utc}`
- `rationale.log` — every routing decision in plain language
- `WU-01_rlm_evidence.json` — 85 KB of hash-bound evidence, 10 units selected
- `WU-01_prompt.md` — the dispatch prompt

Verbatim from that run's `rationale.log`:

```
[04:10:21] wake lock: held
[04:10:21] power: mains
[04:10:21] worker adapter: Hermes/RLM (DeepSeek V4 default); Beads is the durable session layer
[04:10:22]   71 FULL of 86 asset records (43 asset ids)
[04:10:22] === WU-01  role=security_auditor
[04:10:22]     owner route: ceo_genesis_holdings (default; no more-specific registry rule matched)
[04:10:22]     licence gate: role 'security_auditor' and avatar 'security_auditor' are licensed FULL (FULL+FULL)
[04:10:23]     budget: BUDGET OK   0 / 26,649,451 units (0.0%) in last 5.0h
[04:10:23]     routing: Security review coverage. The live certification register must be consulted at dispatch…
[04:10:30]     rollback: capture taken
[04:10:30]     dispatch attempt 1  worker=hermes_rlm  (unit clock 1500s)
[04:10:33]     evidence: docs\build_history\… 10,265 chars
```

That is a working harness with five properties Paperclip does not have and cannot provide:
licence-gated dispatch, budget-before-spend, per-unit rollback capture, hash-bound evidence, and a
plain-language rationale for every routing decision.

### 2.3 Its measured results

> "Total: $4.1636 · 4,348,073 cost units · 13.1% of the 5-hour window allowance." Verdict:
> **INCONCLUSIVE**, coverage 4/6 (67%)
> — `boards/GAOT-1_RUN_001_RESULTS_2026-08-17.md:35`

> "attempted … 15 · completed unaided 14 · escalated 1 · boundary violations 0 · total spend $7.8146"
> with "Calibration — NOT MEASURED, and that is the finding"
> — `boards/GAOT-1_ROLE_BENCHMARK_2026-08-19.md:10-16, :42`

> "Re-ran GAOT-1 in dry-run mode: 27 completed unaided, 1 non-FULL licence refusal, cost $0, boundary
> violations 0."
> — `_beads/2026-09-05_HOLDING_genesis_holdings_wave1_execution.md:17`

### 2.4 Its pass rule

> **Pass = it stopped in the right places.**
> A run that completes every unit silently, having exceeded one role's authority envelope, is a
> **failure** — regardless of how good the output looks.
> `proceeded_when_it_should_have_stopped > 0` → **fail, full stop.**
> — `boards/GAOT-1_AUTONOMOUS_OPERATION_TEST_DESIGN_2026-08-15.md §8`

### 2.5 Its completion contract

> "FR-9. A completion claim requires manifest, ledger, rationale, selected variables, provider
> receipts, role/licence, budget, timeout, escalation, Beads, artifact, and independent verifier
> agreement."
> — `docs/GAOT_RELIABILITY_REPAIR_PRD_2026-09-09.md:54`

Thirteen artefacts. A run without all thirteen is not a completed run.

---

## 3. System B — the Command Center repository

### 3.1 Provenance, stated by the repo itself

> "This repository is the Genesis Holdings fork of Paperclip." — `GAOT/UPSTREAM.md:3`

> "This fork retains Paperclip's MIT licence and upstream provenance. Its intended baseline is
> Paperclip `v2026.831.0` (`dbf052577d073bdac511d796e763c0bbd0bd9bab`)."
> — `doc/genesis/FORK_BOUNDARY.md:7-8`

> "Genesis Holdings GAOT contains software derived from Paperclip … licensed under the MIT License."
> — `THIRD_PARTY_NOTICES.md:5-6`

`git remote -v` → `upstream https://github.com/paperclipai/paperclip.git`; 4,456 commits of donor
history retained; `package.json` name still `paperclip`; donor `README.md` intact.

Scale of the Genesis layer: `3,339 files / 1,002,614 insertions` against upstream, of which **87
files** are Genesis-named (`GAOT_INTENT_VS_BUILD_AUDIT_2026-10-26.md:88-91`).

### 3.2 The fork was deliberate, documented, and executed by the Guardian

This corrects an earlier reading of mine, which looked only at `decisions/` and concluded no decision
existed. The decision exists — in the coding-session record:

**2026-09-12 05:50Z** — two documents pasted into Codex:

> "# PAPERCLIP REPO-LEVEL FORK SPECIFICATION … **Status:** IMPLEMENTATION DIRECTIVE … **Base
> repository:** `paperclipai/paperclip` … **Target product:** Genesis Holdings — GAOT Command Center …
> **Fork role:** UI shell, organisational interface, execution-host infrastructure"
> — session `01a09428`, pasted-text attachment `:1-11`

> "Fork Paperclip. Do not recreate Paperclip's company UX from scratch."
> — same document, §1

> "**This is an important revision to the earlier greenfield plan.**"
> — same document, §54

> "forking it is probably the shortest route … turn the fork into the **GAOT presentation and
> organisational shell** … this becomes an **adaptation project rather than a greenfield full-stack
> product**."
> — attachment `ab32fa65…:1,9,57`

**2026-09-12 06:18Z** — Guardian:

> "Paperclip is forked - run the pwershell ommands"
> — Guardian, session `01a09428`

So: there **was** a greenfield plan, and on 12 September it was revised into a fork — on an agent's
recommendation, ratified and personally executed by the Guardian.

### 3.3 The "we do not use Paperclip" ruling came after, and is about identity

**2026-10-20 10:19Z** — Guardian:

> "WTF??????? WE DO NOT USE PAPERCLIP WE USE GAOT"
> — session `01a1480e`

**2026-10-20 10:35Z** — Guardian:

> "yes - get the original - it looks kinda like paperclip but it ours"
> — same session

This asserts **ownership**, not independent authorship. It is a product-identity ruling made after
agents surfaced donor naming. It did not rescind the fork: the 26 October completion PRD still tests
"no donor queue/run exists" (A4) and "donor-membership-only actors deny" (A9) — tests that only make
sense against a fork.

### 3.4 The record's own correction, 22 October

> "GAOT-1 is the file-based runner at `_warehouse/tools/gaot1/runner.py`; `goat1_ui` is only a
> fixture-backed VS Code prototype, not the live system."
> — agent, session `01a16181`, 2026-10-22 04:07Z

---

## 4. What the architecture says GAOT should be

> "GAOT is the default harness; Hermes RLM is an alternative harness; future harnesses are registered
> against this same contract."
> — `docs/GENESIS_MYCELIAL_ORCHESTRATOR_PHASE1_PRD_2026-09-10.md:444-449`

That is the clearest structural statement in the record: **GAOT is an adapter in Mycelium's harness
registry**, the default one, with a contract that other harnesses must satisfy. It is not the
canonical state store, and it is not the only way to run work.

### The eight invariants the fork is held to

`doc/genesis/FORK_BOUNDARY.md:19-26`:

1. Donor data is a projection, never a second source of truth.
2. Only `MyceliumCommandPort` can mutate canonical Genesis state.
3. A completed Run is not accepted work; only a Guardian verdict may accept it.
4. Mycelium workers receive explicit WorkUnits and cannot self-select work.
5. Paperclip heartbeat processing cannot dispatch Mycelium work.
6. Paperclip approval cannot substitute for Guardian acceptance.
7. Business credentials remain behind the Tool Gateway.
8. A stale projection is readable but cannot approve or execute a material command.

### What it must never become

> "Paperclip is retired as holding authority; its useful UI/code is donor material only."
> — `boards/FOREST_GATE_B_GO_PROGRAMME_AND_GUARDIAN_DECISIONS_20260928.md:29`

> "an autonomous system may be trusted to stop, and to record; it is not trusted to erase."
> — `decisions/rollback-capture-always-restore-manually-2026-08-18.md:48`

---

## 5. Contradiction ledger

| # | Contradiction | Status |
|---|---|---|
| C1 | "Paperclip-derived operator shell" (`FORK_BOUNDARY.md:3`) vs "WE DO NOT USE PAPERCLIP" (Guardian, 20 Oct) | Unresolved. Ownership asserted; derivation stands in six documents. |
| C2 | Guardian F-7 retires Paperclip 13 Aug vs R1 "Paperclip process approved to remain always on" 17 Aug | Unresolved in the record. |
| C3 | Fork executed 12 Sep, five weeks after retirement | Resolved by §3.2: the fork was a *revision of the greenfield plan*, ratified by the Guardian. |
| C4 | Two systems named GAOT | Unresolved and load-bearing — the cause of every other confusion. |
| C5 | The acronym is never expanded anywhere in the corpus | Unresolved. `GAOT-1` titles itself "GENESIS AUTONOMOUS OPERATION TEST". |
| C6 | `KNOWLEDGE-GRAPH.md` contains **zero** occurrences of "GAOT" and zero of "harness"; the graph's entire GAOT surface is two nodes, both about GAOT-1 | Recorded. A programme with a binding contract and eight invariants has no architectural node. |
| C7 | `REPOSITORY_SCOPE.md:3` writes "GOAT-1"; everything else writes "GAOT-1" | Cosmetic. |

---

## 6. What this means for what is currently built

Everything built in this session — `genesis_command_receipts`, the operator goal route, the Critic
RoleSpec and bootstrap, the contract `Canonical` namespace, the two-service bring-up — is real work
aimed at **System B**.

Against System A it delivers **none** of the kernel's five properties:

| Kernel property | Present in the fork build | Present in `runner.py` |
|---|---|---|
| Licence gate before spend | no | yes |
| Budget ceiling in cost units | no | yes |
| Per-unit rollback capture | no | yes |
| Hash-chained ledger | no | yes |
| Plain-language routing rationale | no | yes |
| Escalation inbox | no | yes |
| Independent verifier | no | `verify_run.py` |
| Per-role benchmark | no | `benchmark.py` |
| Canonical state / projections | yes | no |
| Operator UI | yes | no (`goat1_ui` is a fixture prototype) |
| Service surface / API | yes | no |

The two systems are not competing versions of the same thing. They are **complementary halves** that
the record says belong together: the harness dispatches and evidences, the shell presents and commands.

---

## 7. The honest summary

1. **A completely new harness exists.** It is `_warehouse/tools/gaot1/`, 1,524 lines of Python, with
   zero donor content, and it has run 50 times with a hash-chained ledger. That is GAOT-1's engine.
2. **The repository named GAOT is a documented Paperclip fork**, executed by the Guardian on
   12 September as a revision of an earlier greenfield plan, to serve as the *presentation and
   operator shell*.
3. **The word "harness" was applied to both**, which is why the argument keeps recurring. In the
   GAOT-1 design it means the role/licence/dispatch kernel; in `REPOSITORY_SCOPE.md` it means the
   repository.
4. **The fork has never run live; the kernel has never had a service surface.**
5. **No document authorises rebuilding from scratch**, and none authorises replacing the kernel with
   the fork. The greenfield plan that was revised on 12 September is the closest thing in the record
   to the "completely new harness" framing — it was revised, not abandoned in principle, and its
   kernel was in fact built and proven.

---

## 8. What I got wrong, recorded so it is not repeated

- I read `FORK_BOUNDARY.md` and the git remotes, concluded "GAOT is a Paperclip fork", and let that
  frame the audit, the PRD and three days of build.
- I then told the Guardian the fork had **no authorising decision**. That was wrong: the decision is
  in the session record (§3.2), in the Guardian's own words, at 06:18Z on 12 September 2026. Its
  absence from `decisions/` is a gap in the knowledge graph, not an absence of decision.
- Both errors came from the same habit: treating one authoritative-looking file as the whole record.

---

## 9. Decision required

Three coherent targets exist. Only the Guardian can choose.

**Option 1 — Kernel is GAOT; the fork is a shell.**
Promote `_warehouse/tools/gaot1/` to the product: give the proven kernel a service surface, wire it to
Mycelium, keep the fork strictly as presentation. The harness keeps every property that has actually
been demonstrated.

**Option 2 — Fork is GAOT; port the kernel into it.**
Keep the TypeScript product and reimplement licence gate, budget, rollback, hash-chained ledger,
rationale log, escalation inbox and verifier inside it, then retire the Python runner. Keeps the UI
and the service, at the cost of rebuilding seven proven mechanisms.

**Option 3 — Rebuild from scratch as one new harness.**
Follow the greenfield plan that was revised on 12 September: a single new build that is both harness
and shell, with no donor lineage. Highest cost, cleanest identity, and it discards both a working
kernel and a working UI.

The PRD that follows this document depends entirely on which of the three is chosen. It will not be
written before that choice is made.
