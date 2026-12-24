---
name: dbread-page-count-corrected-six
type: decision
tags: [dbread, margin-leak, correction, graph-integrity, worker-retrieval]
relevance: [ceo-genesis-holdings]
strength: 7
date: 2026-11-10
source-session: jarvis-vps-worker
workspace: genesis_holdings
status: resolved
related: [[dbread-buyer-facing-margin-leak]]
---

# DECISION: The DBread Margin Leak Affected Six Pages, Not Seven

## Ruling

The lesson node `dbread-buyer-facing-margin-leak` now states **six** pages, not seven. The fix
record is authoritative over the initial flag: seven was the number of pages *built and flagged* in
the first report; six is the number the fix pass found actually carrying the internal margin panel.

## Evidence

- Fix record, `_beads/2026-09-11_SESSION_genesis_holdings_chat-genesis_holdings-c27df4c0-96f3-41dc-978c-280125a08623.md`,
  completed event: *"Margin-arithmetic panel removed from all six pages that had it (the three
  renamed above, plus No Lookahead, Cutover Kit, Understory)"*.
- The same session's earlier flag: *"my seven landing pages put DBread's internal margin arithmetic
  directly on the public buyer-facing page"* — the claim made before the fix pass enumerated them.
- The build list in the same record names 7 pages, then 8 with Understory; three of them (Assay,
  Naming Booth, and one other) never carried the panel.

## How it was found

The VPS worker, answering a retrieval test against a read-only copy of this graph, reported the
discrepancy unprompted. It filed the correction as a proposal rather than editing. The Guardian
approved the proposal on 2026-11-10; the two replacements it specified were applied to the lesson
node verbatim.

## Left alone deliberately

The raw harvest captures (`decisions/harvest-candidate-a1bf58ce351afea7.md`,
`harvest_queue/pending_nodes/…`, `harvest_queue/QUEUE_2026-09-01_0700.md`,
`harvest_queue/triage/triage_2026-09-09.json`, `harvest_queue/_processed/GENESIS_MYCELIUM_WU-e0cd951f…`)
still contain "seven landing pages". They are source evidence of what was said at the time, not
distilled nodes, and rewriting a capture would destroy the record that makes this correction
auditable. The lesson node is the canonical reading.
