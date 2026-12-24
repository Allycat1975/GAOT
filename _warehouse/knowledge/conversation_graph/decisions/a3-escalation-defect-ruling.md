---
name: a3-escalation-defect-ruling
type: decision
tags: [a3-escalation, gate-rejection, defect, blueprint, stop-and-ask]
relevance: [ceo-genesis-holdings]
strength: 8
date: 2026-08-24
source-session: 014d2758
workspace: genesis_holdings
status: resolved
related: [[test-passes-scaffolding-fails-reality]]
---

# DECISION: A3 Escalation Must Stop and Ask on Gate Rejection

## Body
Guardian ruling on a real defect: A3 escalation is 0/2 — when the gate rejects work, the blueprint records "failed" instead of stopping and asking.

The correct behavior is to stop and ask, not to record a failure and continue. This is identified as the highest-value next fix.

Approved by Guardian 014d2758 on 2026-08-24.