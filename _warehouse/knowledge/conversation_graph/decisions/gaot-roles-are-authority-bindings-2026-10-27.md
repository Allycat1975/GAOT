---
name: gaot-roles-are-authority-bindings-2026-10-27
type: decision
tags: [gaot, roles, authority, licence, jev, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform]
strength: 9
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
---

# GAOT roles are authority bindings, not context partitions

## Ruling

Guardian, 2026-10-27, answering whether GAOT's 43 roles are legitimate licence/authority bindings or the anthropomorphised-role anti-pattern:

> "legitimate licence/authority bindings"

A role in GAOT denotes *what an actor is licensed and authorised to do* — it is the unit the licence gate, the authority check and the boundary check bind to. It is not a context-partitioning device.

## Consequences

1. **The HumanLayer anti-pattern does not apply to GAOT roles.** "Sub-agents are for controlling context, not for anthropomorphising roles" is a statement about *sub-agents*, not about authority subjects. Both can be true at once.
2. **Any sub-agent added for tool work must be for context, not for role-play.** The distinction is now explicit and must be enforced in design review.
3. **It raises the stakes on `role.select`.** Choosing among 43 roles is choosing *who is licensed to act*, not which persona answers. A 0.04 declared margin on an authority decision is materially worse than the same margin on a context decision, and the case for demoting it to record-only until calibrated against the role benchmark gets stronger, not weaker.
4. **A role cannot be inferred from task text alone.** If a role is an authority subject, the licence gate — not a token-similarity classifier — is the correct selection mechanism.
