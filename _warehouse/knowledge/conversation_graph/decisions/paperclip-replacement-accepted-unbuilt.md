---
name: paperclip-replacement-accepted-unbuilt
type: decision
tags: [paperclip, hold-d013, architecture, drift]
relevance: [hermes, ceo]
strength: 6
date: 2026-08-11
workspace: genesis_holdings
status: resolved
approved: 2026-08-11 Guardian
resolved: 2026-08-12 Guardian-approved Genesis Mycelium Phase 0 pilot
source: harvest_convert_ollama.py from HERMES_2026-08-11_2732ea03.md
---

# Paperclip replacement direction accepted but not built

## Architecture reconciliation - 2026-08-12

The replacement architecture must treat both of these Research workspaces as canonical inputs:

- `C:/Users/Laurien/Downloads/Research/role_factory`
- `C:/Users/Laurien/Downloads/Research/ai_native_org_workspace`

The resulting control-plane contract is:

- Genesis CEO remains the portfolio orchestrator, reviewer, and legible executive interface.
- Executable capability is a certified `ROLE(BASE x DOMAIN x STATE) + AVATAR + CONTEXT` assembly.
- Role, Avatar, Runtime, ExecutionNode, and live Context remain separate and versioned.
- DeepSeek through Hermes is a replaceable worker Runtime, not the identity or authority of a Role.
- Goal Keeper, Opportunity Detector, Executor, Critic, and Memory Keeper are internal processing functions.
- Evolution operates on organisational structure, proposes changes only, and never self-certifies.
- Reversibility and blast radius gate irreversible action; worker trust cannot bypass this gate.
- Conditional approval has no effect until its conditions are independently evidenced in writing.
- Hermes session persistence supports continuity, while typed reviewed memory is harvested into Beads and the conversation graph.

The complete analysis and Phase 0 build contract are in
`docs/GENESIS_MYCELIAL_ORCHESTRATOR_ANALYSIS_2026-08-12.md`. The architecture is specified but the
walking skeleton was built and passed its first live recovery pilot on 2026-08-12. The original drift
warning is resolved at Phase 0 scope; production hardening remains later-phase work.

Paperclip replacement direction was accepted (HOLD-D013) but the full architecture decision was not actioned into a build — a decision without a build. This is a drift risk: an accepted direction that never becomes a working system. Sequence the build after the launcher-fragility fix to avoid re-touching the same fragile runtime.
