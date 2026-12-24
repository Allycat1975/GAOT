---
name: harvest-automation-0600-and-harvest-command
type: decision
tags: [harvest, knowledge-graph, automation, scheduled-task, slash-command, capture-pipeline]
relevance: [ceo-genesis-holdings, company-secretary]
strength: 8
date: 2026-07-16
source-session: 165968ab
workspace: genesis_holdings
status: resolved
related: [[harvest-automation-never-existed]], [[conversation-knowledge-graph-harvest]], [[session-close-harvest-protocol]]
---

# Harvest automation approved — `batch-harvest.ps1` at 06:00 daily + a `/harvest` slash command

## The decision (Guardian, 15/07/2026, late evening)
> *"batch-harvest.ps1 at 06:00 - Approved lets also have a slash command called /harvest"*

Both were built the same session:
- **Scheduled task `Genesis Knowledge Harvest`** — runs `batch-harvest.ps1` daily at 06:00.
- **`/harvest` slash command** — on-demand, does extract-then-convert and carries the rules.

## The limitation that must not be forgotten
**The 06:00 automation only EXTRACTS. It does not convert.** The harvest is two stages and stage 1
alone changes nothing in the graph:

1. **Extract** (`batch-harvest.ps1`, automated) — reads session `.jsonl` logs, writes a QUEUE file +
   one Bead per session, advances `.harvest_state`. **This creates no knowledge nodes.**
2. **Convert** (needs an agent) — turns the queue's signals into deduped graph nodes. **Only this
   makes the graph current.**

**Diagnostic:** if someone says "the harvest ran" and the node count has not moved, stage 2 never
happened. Conversion is inference-and-judgement bound, not compute bound — a GCP VM running headless
Claude would do exactly what an interactive session does, at the same speed, so building one to
"speed it up" is paying for a VM to watch the same model think.

## Why this was needed
The graph had been frozen since 13/07 because **there was no harvest automation at all** — the job
everyone believed was harvesting at 06:30 was the backup ([[harvest-automation-never-existed]]).
