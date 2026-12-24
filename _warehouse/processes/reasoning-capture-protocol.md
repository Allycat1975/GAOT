# PROTOCOL — Reasoning Capture (mandatory, all chats, all ventures)

**Node type:** governance/process · **Status:** MANDATORY · **Instituted:** 2026-07-04
**Guardian directive:** Alastair Finlayson-King · **Scope:** cross-portfolio (every company, every session)
**Consolidated into `_warehouse/processes/` 2026-07-13** (system-coherence pass — all governance processes now live together; see `PROCESS_INDEX.md`). Original path `_warehouse/knowledge/techniques/reasoning-capture-protocol.md` now points here.

## The rule
When any chat/session's **insights or processes** are written to the knowledge base, beads, or
any memory store, the **reasoning ("thoughts") behind each decision must be captured — not only
the conclusion.** A bead that records *what* was decided without *why* is now considered incomplete.

## Why (the rationale for the rule about capturing rationale)
The reasoning is the reusable, transferable asset. Conclusions age and get superseded; the
*thinking* transfers to new problems. We were routinely discarding it. It is also the hardest thing
for a competitor to copy — an institutional habit of recorded reasoning is a moat.

## What "reasoning" means here
- The **why** behind each decision, including options considered and rejected.
- **Honest calibration**: what is proven vs. analogical vs. assumed (state it explicitly).
- **Failure reasoning**: when something was wrong, why it was wrong and what the diagnosis was.
- Attribution: whose insight it was (Guardian vs. agent).

## Required format (add to every bead / KG insight going forward)
Every logged insight/process gets a **`## Reasoning / Thinking`** section (or inline "**Thinking:**"
lines) alongside the outcome. Template:
```
### Decision: <what>
Thinking: <why; alternatives weighed; what made this the call>
Calibration: <proven | structural-analogy | hypothesis | assumption>
If it failed/changed: <the diagnosis, not just the fix>
Attribution: <Guardian | agent | joint>
```

## Enforcement
- Applies to: `creative-director`, `conversation-harvester`, `media-knowledge-graph`,
  `legacy-data-graph`, `documentation-and-adrs`, and every skill that writes to KG/beads/memory.
- The harvester skills must extract **reasoning**, not only entities/conclusions, going forward.
- Confirmed at each quarterly Warehouse review (same channel as `creative-quality-gate`).

## Retroactive obligation
All previously-extracted data must be enriched with reasoning where recoverable. **Honest limit:**
internal chain-of-thought from past sessions was not persisted and is not recoverable verbatim;
what IS recoverable is the *visible reasoning* in stored transcripts, re-harvestable by re-running
the harvester with reasoning extraction enabled. Where no reasoning was ever stated, mark the entry
`reasoning: reconstructed` or `reasoning: unrecoverable` rather than inventing it.

**First applied:** `docs/SESSION_REASONING_2026-07-04_FOREST_ConditionalCreativity.md`.
**Related:** [[session-close-harvest]], [[decision-artifact-reconciliation]], [[ceo-operational-awareness]]; memories `feedback-capture-reasoning`, `feedback-verify-before-notify`.

## Structured model-decision traces

For material model-assisted decisions, use `_warehouse/knowledge/techniques/model-decision-trace.md`.
It extends this protocol with source hierarchy, role influence, evaluation criteria, tuning levers
and counterfactuals. It records inspectable decision rationale and must not be described as private
hidden chain-of-thought.
