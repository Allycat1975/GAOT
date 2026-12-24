---
name: usage-efficiency-protocol
type: process
version: 1.0
created: 2026-07-13
updated: 2026-07-13
guardian_approval: required (J.7)
applies_to: ALL Genesis workspaces — genesis_holdings, agora, lex, ip_access, temenos, and all brand/company nodes
frequency: EVERY session — this is a standing operating discipline, not a triggered event
---

# USAGE EFFICIENCY PROTOCOL
## Getting the same Genesis work done for materially less limit usage

**Why this exists.** A usage audit (7-day, this machine) showed the cost is NOT coming from doing
more work — it is coming from *how* sessions are run:

| Driver | Share of usage | Root cause |
|---|---|---|
| Sessions run at **>150k context** | **87%** | Loading whole trees; never compacting; one session spanning many unrelated tasks |
| Sessions active **8+ hours** | **57%** | Background/`/loop` sessions left running; no bound; polling instead of waiting on notifications |
| **Subagent-heavy** sessions | **56%** | Fanning out avatars/agents by reflex; every subagent runs its own priced requests on the parent model |

None of these are "work we needed to do." They are **operating habits**. This protocol fixes the
habits. It composes with — and does not replace — Rule 6 ("Load only what you need") and the
capture stack in `PROCESS_INDEX.md`.

**Target:** cut limit-usage per unit of Genesis output by ~40% without cutting output.

---

## THE THREE RULES (memorise these — they are the whole protocol)

### RULE 1 — CONTEXT DISCIPLINE (attacks the 87%)
Cost scales with how much context is live on *every* request, even when cached. A 180k-context
session pays the 180k tax on every single turn.

**Do:**
- **`/clear` when you switch tasks.** A new task = a new context. Do not run "Temenos trading" and
  "FOREST palette" and "board minutes" in one continuous session.
- **`/compact` mid-task** the moment a single task's context crosses ~120k, or after any large file
  dump / big tool output you're done with.
- **Load by routing table, never by tree.** Use the CLAUDE.md routing table + CONTEXT.md pointers.
  Never load a whole workspace, whole `_warehouse/`, or whole research corpus into context. Read the
  specific file the router points to.
- **Ask agents for conclusions, not dumps.** When you need a broad search, use the `Explore` agent
  (returns the conclusion, not file contents) rather than reading 30 files into the main thread.

**Don't:** keep a session open "just in case"; re-read files already read this session; paste large
outputs you can reference by path.

### RULE 2 — SESSION BOUNDING (attacks the 57%)
Long-running and `/loop`/background sessions are the single most expensive shape of work because they
accumulate context AND run for hours.

**Do:**
- **Bound every loop.** Autonomous/`/loop` work must have an explicit stop: a task count
  (`Iterations: N`), a deadline, or a clear done-condition. No open-ended "keep going forever" loops.
- **Wait on notifications; do not poll.** Harness-tracked background work re-invokes you when it
  finishes. Do NOT wake on a short timer to check on it. For loop pacing default to **1200–1800s**
  idle ticks, not 60s.
- **Pick the interval to match the thing you're waiting on.** An 8-minute CI run = one ~480s check,
  not eight 60s checks.
- **Close finished sessions.** The morning-briefing and Stage-05 loops are the *only* sanctioned
  long-lived sessions. Everything else ends when the task ends.

**Don't:** leave a session running overnight unless it is a registered, intentional loop; sleep-poll
in a tight loop; run a `/loop` with no bound "to be safe."

### RULE 3 — SUBAGENT DELIBERATION (attacks the 56%)
Every subagent/avatar spawn is a fresh, cold context that re-derives what the main thread already
knows, and runs its own priced requests — on the parent model unless told otherwise.

**Do:**
- **Spawn only when the task genuinely needs a distinct role or true parallelism.** A task with
  "several parts" or "be thorough" is NOT a reason to spawn — handle it inline.
- **Right-size the model.** Simple/mechanical subagent work → configure `haiku`. Reserve Opus-tier
  subagents for genuinely hard reasoning. (Board avatars, security-auditor, senior-developer earn
  their model; a file-rename sweep does not.)
- **Reuse, don't re-spawn.** Continue an existing agent via `SendMessage` (context intact) instead of
  a fresh `Agent` call that starts cold.
- **Batch the fan-out.** If you must run several independent agents, dispatch them in one turn rather
  than serially waking the main thread between each.

**Don't:** spawn a subagent for something a single tool call answers; run 6 avatars when the Guardian
asked one question; default to the heaviest model for trivial subtasks.

---

## THE 10-SECOND PRE-FLIGHT (run before any substantive session)
```
1. Is this a NEW task vs what's already in context?      → /clear first
2. Will I load a folder/tree/corpus?                      → No. Route to the one file.
3. Is this a loop/background run?                          → Give it a bound (count/deadline/done-cond)
4. Am I about to spawn an agent?                           → Does it need a distinct role? Right model?
```

## THE SESSION-CLOSE CHECK (add to the harvest checkpoint)
When running `session-close-harvest`, add one line:
```
USAGE HYGIENE: context peaked at ~__k | loops bounded? Y/N | subagents spawned: __ (justified? Y/N)
```
This makes the three drivers visible per session so drift is caught by the morning briefing, exactly
like the capture triad catches knowledge drift.

---

## ENFORCEMENT & OWNERSHIP
- **Every avatar/CEO** operates under these three rules by default — they are appended to the standard
  avatar operating instructions on next `deploy_avatars.ps1` run.
- **The morning briefing** adds a **Usage Hygiene** line: yesterday's peak context band, count of 8h+
  sessions, and subagent-heavy session count (from the same local session data the audit used), so the
  trend is watched, not guessed.
- **Stage 05** reviews the trend monthly and proposes tightening if any driver climbs.
- **Enforcement owner:** `ceo_genesis_holdings` avatar (holding) + each company CEO avatar — same
  owners as the capture stack.

## HOW THIS COMPOSES WITH THE STACK
This is a **discipline layer** over the capture stack, not a new silo. Capture (1–4) ensures nothing
is lost; this protocol ensures capture and work are done **cheaply**. Both are enforced at the same
two moments: **session open** (pre-flight above) and **session close** (harvest + hygiene line).

---

## CROSS-WORKSPACE APPLICATION (the "system-wide" part)
Drop this reference block into each workspace's CONTEXT.md (top, under any header), identical to how
`session-close-harvest` was propagated:

```markdown
## USAGE EFFICIENCY — STANDING RULES
Run under the Usage Efficiency Protocol every session:
1. /clear on task switch; /compact past ~120k; route to one file, never load a tree.
2. Bound every loop; wait on notifications, don't poll; close finished sessions.
3. Spawn subagents only for a distinct role or real parallelism; right-size the model (haiku for simple).
Process: `genesis_holdings/_warehouse/processes/usage-efficiency-protocol.md`
```

---
*usage-efficiency-protocol.md | v1.0 | Warehouse Process | 2026-07-13*
*Guardian approval required before this process is authoritative (J.7)*
*Applies to all Genesis workspaces as of 2026-07-13*
