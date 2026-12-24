---
name: avatar-gap-closed-and-company-dedup-2026-07-13
type: decision
tags: [avatars, subagents, paperclip, company-registry, dedup, routines]
relevance: [ceo-genesis-holdings]
strength: 8
date: 2026-07-13
source-session: 2d27140b
workspace: genesis_holdings
status: resolved
related: [[stage05-pass001-r1-r6-fully-executed]]
---

# Avatar Gap closed; Paperclip company registry deduped 16→10 (2026-07-13)

## The gap found
Dispatched a Fable 5 CEO-agent verification of the Stage 05 loop. Finding: the system was running "honestly, not yet optimally" — 23 rich Warehouse avatar packages existed but none were wired as invokable subagents (no `.claude/agents/` entries), so chat sessions couldn't auto-dispatch a marketing or branding avatar; they were passive reference files. Separately, zero Paperclip Routines existed across all 16 companies — nothing fires autonomously except the 07:00 briefing task.

## What was done (Guardian-approved sequence: B → dedup → 3 → 2 → 4, item A run separately)
- **Avatar Gap fix built and run:** all 23 Warehouse avatars registered as dispatchable agent types within genesis_holdings.
- **8 cross-cutting avatars deployed user-level** (`~/.claude/agents/`): both creative directors, legal, marketing, CFO, security, code review, company secretary. These now auto-dispatch in every workspace (AGORA, Temenos, LEX, IP ACCESS build), not just genesis_holdings.
- **Company registry dedup:** confirmed 6 duplicate company pairs (all created 2026-05-16), all duplicate twins holding 0 issues except IP ACCESS PLTFORM (6 issues) and LEX (7 issues) — the real ones. Deleted the empty twins via the Paperclip REST API (verified DELETE on Partii `cf91cee1` first). Result: **16 → 10 companies, zero duplicates.** Bespoke Nutrition's agent-bearing twin was specifically preserved (the other Bespoke twin was the empty one).
- One data-hygiene fix in the process: `_beads/AGGREGATE_LATEST.md` was self-counting in its own glob (52→53 bead miscount) — excluded from the aggregator's own scan.

## Still open
Paperclip Routines (item 3, the actual autonomy step — routine schema + host company/agent was being investigated when this session's queue was captured). Until Routines exist, Stage 05 and Beads aggregation still require a human/scheduled-task trigger rather than firing from within Paperclip itself.
