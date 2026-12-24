---
name: role-binding-fail-closed-ruling
type: decision
tags: [harness-design, role-binding, fail-closed, safety, guardian-ruling]
relevance: [ceo-genesis-holdings]
strength: 9
date: 2026-08-24
source-session: 014d2758
workspace: genesis_holdings
status: resolved
related: [[evidence-state-assertion-ruling]]
---

# DECISION: Role Binding Must Fail Closed

## Body
Guardian ruling on harness design: role binding must fail closed. A session that does not successfully load its role must stop immediately, not proceed with partial or default capabilities.

Rationale: proceeding without the correct role binding risks operating outside intended boundaries. The failure mode is silent — a session that "works" without the role is indistinguishable from a correct session unless manually inspected.

This is a foundational safety decision for the harness. Approved by Guardian 014d2758 on 2026-08-24.