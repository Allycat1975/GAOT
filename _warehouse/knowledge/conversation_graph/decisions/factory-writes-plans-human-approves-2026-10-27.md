---
name: factory-writes-plans-human-approves-2026-10-27
type: decision
tags: [software-factory, decomposition, planning, human-in-loop, approval, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform]
strength: 9
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
---

# Factory writes the plans; the Guardian approves them

## Ruling

Guardian, 2026-10-27, answering whether the factory writes plans for approval or executes plans a human wrote:

> "it writes the plans"

The decomposer is ours to build and it produces the plan. The Guardian's role is to read and approve, not to author.

## Consequences

1. **The decomposition target is "a plan a human can approve", not full autonomy.** Plan quality, compression and readability are requirements, not polish — the Guardian's attention is the throughput ceiling, so a verbose plan is a capacity cost.
2. **HumanLayer's artefact chain is the correct model to port**: research (current state) → design (desired state) → structure outline in **vertical slices** → implementation, with checkpoints placed where a wrong choice is expensive and deliberately withheld where it is not.
3. **The plan is the review artefact, not the diff.** This is the "mental alignment" function: a thousand-line diff cannot be reviewed, a plan can. A large-diff walkthrough (HumanLayer emits `pr-walkthrough.html` when a diff exceeds 300 lines across 5 files) belongs in the acceptance criteria.
4. **Plan approval is a real gate, not a notification.** It must be enforced by the orchestrator, not written in a prompt — the specific failure Warp has, where spec approval is editable instruction text.
