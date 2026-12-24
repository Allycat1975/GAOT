---
name: ceo-operational-awareness-approved
type: decision
tags: [ceo, inventory, deliverables, process, operational-awareness, drift, capture]
relevance: [ceo-genesis-holdings, ceo-platform-web3, ceo-temenos, ceo-agora-protocol, ceo-lex, company-secretary]
strength: 8
date: 2026-07-14
source-session: 2d27140b
workspace: genesis_holdings
status: resolved
related: [[four-ceo-operating-model-rollcall]], [[approved-decisions-lack-evidence-trail]], [[conversation-knowledge-graph-harvest]]
---

# CEO Operational Awareness — approved and wired (14/07/2026)

## The decision
> **Guardian:** *"That proposal (`_warehouse/processes/ceo-operational-awareness.md`) Approved — do
> you need anything else now?"*

This supersedes the earlier "proposal awaiting Guardian approval" status. The process is **approved
and live**, with FOREST as the pilot.

## What it fixes
Work that was **built and then missed** — deliverables produced by a CEO agent that nobody surfaced,
actioned, or shipped. The fix is a per-CEO **Operational Inventory** tracking each deliverable through
**PRODUCED → ACTIONED → SHIPPED**, fed automatically by file-write capture and surfaced in the morning
briefing (§A3).

## What was built the same session
- **Automatic deliverable-capture in `batch-harvest.ps1`** — it now detects every `Write`/`Edit` file
  event and writes provisional deliverable candidates to `_inventory/_queue/`, with **zero human
  step**. Tested end-to-end: **327 deliverables auto-captured** on first run, including the FOREST
  outreach corpus and the AGORA code.
- **Routing correction:** the first cut routed by *workspace*, so AGORA files typed in a holding
  session were tagged holding. §4.3 requires routing by **who the work is for**, inferred from the
  path. Fixed.
- **Holding roll-up index:** `_inventory/INVENTORY_INDEX.md` → per-CEO ledgers.

## The related coherence fixes closed alongside it
- **Process stack consolidated** — `reasoning-capture-protocol` moved into `_warehouse/processes/`
  (pointer stub left behind); all six governance processes now live in one place, indexed by
  `PROCESS_INDEX.md`.
- **Drift is now tracked, not just reported** — `boards/DRIFT_REGISTER.md`, maintained daily by the
  briefing, per `decision-artifact-reconciliation` Clause 3.
