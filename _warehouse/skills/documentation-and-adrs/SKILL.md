# SKILL: documentation-and-adrs
## Record the why. The what is in the code. The why is in the ADR.
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/documentation-and-adrs/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, available to all avatars

---

## WHAT THIS SKILL DOES

Produces Architecture Decision Records (ADRs) and documentation for significant decisions. An ADR captures: the decision, the context that made it necessary, the options considered, the rationale for the choice, and the trade-offs accepted. Future agents (human or AI) who encounter this decision will understand why, not just what.

**In Genesis, "architecture" means any significant decision** — not just software architecture. A licensing structure decision, a tokenomics parameter choice, a jurisdictional filing decision, a Warehouse component selection — all qualify.

---

## WHEN TO USE

- Any decision that is difficult to reverse
- Any decision with downstream consequences for other nodes or brands
- Any decision where the rationale will not be obvious from the output alone
- Significant technical choices (stack, protocol, contract design)
- Commercial model choices (licensing structure, pricing, revenue sharing)
- Legal and compliance choices (jurisdiction, filing strategy, entity structure)
- Guardian Judgment Items (every J.X resolution deserves an ADR)
- Whenever you find yourself thinking "this will be confusing later"

---

## ADR FORMAT

```markdown
# ADR-[number]: [decision title]
**Date:** YYYY-MM-DD
**Status:** Proposed | Accepted | Superseded by ADR-N
**Avatar:** [who made this decision]
**Node:** [where this decision was made]
**Paperclip issue:** [issue ID if applicable]

## Context
[What situation made this decision necessary? What constraints existed?
2-4 sentences maximum.]

## Decision
[The decision made. One clear sentence.]

## Options Considered
**Option A — [name]:** [description] | Rejected because: [reason]
**Option B — [name]:** [description] | Rejected because: [reason]
**Option C (chosen) — [name]:** [description]

## Rationale
[Why this option over the others? What evidence, principles, or constraints drove the choice?]

## Trade-offs Accepted
[What did we give up by choosing this option? What risks remain?]

## Consequences
[What changes as a result of this decision? What other decisions does this enable or constrain?]

## Review trigger
[Under what conditions should this decision be revisited?]
```

---

## STORAGE LOCATIONS

| Decision type | Storage location |
|---|---|
| Technical (code, architecture) | `[node]/docs/adr/ADR-NNN-[title].md` |
| Commercial (licensing, partnerships) | `[company]/docs/decisions/ADR-NNN-[title].md` |
| Holding-level | `genesis_holdings/boards/decisions/ADR-NNN-[title].md` |
| IP strategy | `[company]/ip/decisions/ADR-NNN-[title].md` |
| Logged in Beads | Always — tag `type:adr` in the Bead |

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "The decision is obvious." | It is obvious to you now. It will not be obvious to the next agent in 6 months. |
| "We can document it later." | The context decays. Write it while the reasoning is live. |
| "It's a small decision." | Small decisions that turn out to be wrong are the hardest to diagnose without an ADR. |
| "The code/contract/plan explains it." | The what is in the artefact. The why is only in the ADR. |

---

## GENESIS CONTEXT

ADRs are the micro-level equivalent of the GENESIS.md cascade. Where GENESIS.md records strategic purpose and values, ADRs record tactical and operational decisions. Together they form a complete decision trail from holding-level mission down to individual implementation choices.

Every Guardian Judgment Item (J.1, J.2, etc.) should be complemented by an ADR recording the full reasoning, not just the decision label. Future phases of Genesis will depend on understanding why these decisions were made.

---

*documentation-and-adrs | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Available to all avatars.*
