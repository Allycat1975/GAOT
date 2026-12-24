---
name: graph-is-advisory-code-is-record-2026-10-27
type: decision
tags: [governance, knowledge-graph, authority, standing-rule, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform]
strength: 10
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
---

# Graph is advisory; code is the system of record

## Ruling

Guardian, 2026-10-27, asked whether ratified graph rulings bind future engineering work (specifically CODE-D4's GCP/gVisor sandbox decision):

> "graph is advisory - things change"

The knowledge graph records what was decided and why. It does not bind. A ratification is evidence of intent at a date, not a standing constraint. Current code and current instruction win.

## Why it matters

Three consequences that change how audits and agents must work:

1. **A ratified node can be stale without being wrong.** `delegated-authority-matrix-live` (resolved, strength 10, 2026-07-21) is recorded as live with the Guardian's confirmation; an audit written 2026-10-27 read the same item as an open decision. Both can be true.
2. **No agent may cite a node as authority to refuse current work.** Citing the graph instead of checking the code is the same error as citing a status document instead of the artefact.
3. **Staleness is expected, not a defect.** But it must be *dated*: a node's date is part of the claim.

## Paired ruling

Rulings must nonetheless be findable — see [[rulings-must-be-findable-in-code-2026-10-27]]. Advisory does not mean unrecorded; it means non-binding.
