---
name: evidence-state-assertion-ruling
type: decision
tags: [harness-design, evidence-state, access-status, ledger-write, safety]
relevance: [ceo-genesis-holdings]
strength: 9
date: 2026-08-24
source-session: 014d2758
workspace: genesis_holdings
status: resolved
related: [[role-binding-fail-closed-ruling]]
---

# DECISION: Five-Line Closed-Vocabulary Assertion on Every Ledger Write

## Body
Guardian ruling: add a five-line closed-vocabulary assertion on `evidence_state`/`access_status` at every ledger write.

Purpose: prevent silent corruption of evidence state. The assertion uses a closed vocabulary so invalid values fail loudly rather than being accepted.

This directly addresses the recurring failure pattern where tests pass against scaffolding but fail against reality. Approved by Guardian 014d2758 on 2026-08-24.