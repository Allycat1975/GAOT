# DRIFT PREVENTION PROTOCOLS
## The series built 2026-07-29 — prevention, not just detection
### Guardian: "it's useless trying to close the stable door after the horse has bolted."

---

## WHY THIS EXISTS

Everything in `PROCESS_INDEX.md`'s capture stack before today was **detective**: it noticed drift
after the fact — at session close, at the next morning briefing, at the next board meeting, at the
next monthly Stage 05 pass. That's how the graph went two weeks stale before anyone caught it, how
a routing table pointed at an empty folder for weeks, and how a CEO avatar wrote 18 nodes straight
to disk bypassing dedup discipline not once but at least three times running.

Overwatch (`boards/SECURE_CODING_STANDARD_2026-07-15/03_OVERWATCH_CHARTER.md`) was, until today,
the only genuinely preventive control in the whole system — and it's scoped to destructive
filesystem actions only (deletes, overwrites), not content or knowledge drift.

This document is the map of what closes that gap, split by what kind of prevention each drift
pattern actually needs.

---

## THE FOUR PROTOCOLS

### Protocol 1 — Real-time knowledge-graph write gate (hook, PREVENTIVE)
**Catches:** unindexed node files, broken index links, `total_nodes` mismatches — the exact
pattern that recurred at least 3 times (16/07, 23-24/07, 29/07).
**Mechanism:** a `PostToolUse` hook on `Write|Edit`, scoped inside the script to files under
`_warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons}/`. Fires the
instant such a file is written; runs `check_index_sync.ps1`; on FAIL, injects the result straight
back into the same turn via `hookSpecificOutput.additionalContext`, so the agent that just caused
the drift is told before it moves on to anything else.
**Files:** `_warehouse/tools/conversation_graph/check_index_sync.ps1` (the checker, also runnable
on demand/schedule), `_warehouse/tools/conversation_graph/hook_post_write_check.ps1` (the hook
wrapper), wired in `.claude/settings.json`.
**Proven:** a real Edit tool call was made to trigger it (not just a manual pipe-test); a sentinel
file confirmed the hook actually executed via the harness before this was called done.

### Protocol 2 — Real-time routing-table integrity gate (hook, PREVENTIVE + detective backstop)
**Catches:** `CLAUDE.md`/`GENESIS.md`/`CONTEXT.md` routing tables pointing at paths that don't
exist or folders that are empty — the D3 (AGORA) and D9 (Temenos Platform) pattern.
**Mechanism:** same shape as Protocol 1, scoped to `Write|Edit` on any file literally named
`CLAUDE.md`, `GENESIS.md`, or `CONTEXT.md` anywhere in the tree. Also wired into the morning
briefing (§A5) and Stage 05 (Step 1) as a detective backstop, since routing drift can also be
introduced by means other than editing one of those three file types directly (e.g. a referenced
folder being deleted or moved elsewhere).
**Files:** `_warehouse/tools/routing_integrity/check_routing_integrity.ps1`,
`_warehouse/tools/routing_integrity/hook_post_routing_edit_check.ps1`, wired in
`.claude/settings.json` as a second `PostToolUse` entry alongside Protocol 1.
**First real run found:** D3, D9 (both already tracked) plus a new systemic finding — a shared
boilerplate scaffold (`GENESIS_HOLDINGS_PATH` placeholder, `founderPortfolio.js`, wrong avatar
filenames) copy-pasted across ~9 company files and never corrected. Logged as **D11** in
`boards/DRIFT_REGISTER.md`.

### Protocol 3 — Evidence-linked status claims (instruction discipline, PREVENTIVE, judgement-based)
**Catches:** "approved"/"complete"/"✅" language written with no artifact a reader could verify —
the pattern behind the IP ACCESS/LEX board-record contradiction (22 days of an unnoticed false
"approved" claim).
**Why not a hook:** whether a status claim has real evidence behind it requires reading and
understanding content, not just checking a path exists. This is a discipline rule, not automatable
the way Protocols 1-2 are.
**Mechanism:** Rule A in `_warehouse/processes/ceo-session-boot.md` — any agent writing an
approved/complete/done/✅/resolved status must, in the same edit, include a concrete artifact
pointer, or write "approved in principle, artifact pending" instead. Cross-referenced from
`_warehouse/processes/decision-artifact-reconciliation.md` (Clause 3) as its preventive
counterpart — Clause 3 remains the detective backstop for whatever slips through anyway.

### Protocol 4 — Dedupe-before-write discipline (instruction discipline, PREVENTIVE, judgement-based)
**Catches:** avatars writing new knowledge-graph nodes directly to disk (outside `/harvest`)
without checking whether the same fact is already recorded — the root cause of the 5-cluster,
~20-file near-duplicate backlog merged earlier today, and of the pkb-* bypass.
**Mechanism:** Rule B in `ceo-session-boot.md` + reinforced in
`_warehouse/skills/conversation-harvester/SKILL.md` (v1.2) — search the index/graph first, update
in place or explicitly justify why a new node is genuinely distinct. Backed by Protocol 1: even if
an avatar skips this discipline, the hook now catches the resulting unindexed file immediately.

---

## THE SPLIT, AT A GLANCE

| Drift pattern | Can a hook catch it? | Protocol |
|---|---|---|
| Node file written, never indexed | Yes — file existence/link check | 1 (real-time) |
| Routing table points at nothing | Yes — path existence check | 2 (real-time + backstop) |
| "Approved" claim with no evidence | No — needs reading/judgement | 3 (discipline + Clause 3 backstop) |
| Duplicate node written without checking | Partially — hook catches the *symptom* (unindexed), not the *cause* (no search) | 4 (discipline) + 1 (backstop) |

**The pattern going forward:** when a NEW drift type is found, ask first whether a hook can check
it mechanically (file exists? link resolves? count matches?) — if yes, build a Protocol-1/2-shaped
real-time gate. If it requires reading and judging content, it becomes a Protocol-3/4-shaped
standing rule, backed by the existing detective stack (Clause 3, morning briefing, Stage 05) as the
net for whatever the discipline misses. Don't build a new detective-only process for something a
hook could prevent instead — that's exactly the "close the door after the horse bolted" pattern
this series exists to stop repeating.

---

## VERIFICATION

Both hooks were proven to fire on real tool calls (not just manual pipe-tests) via a temporary
sentinel-file prefix, triggered, confirmed, then reverted — the method is repeatable for any future
hook added to this series. Run `check_index_sync.ps1` or `check_routing_integrity.ps1` directly at
any time to see current state without waiting for a write to trigger them.

---

*drift-prevention-protocols.md | Genesis Holdings Warehouse | Built 2026-07-29 | Part of the
`PROCESS_INDEX.md` stack — see item 13.*
