---
name: graph-first-retrieval
type: process
version: 1.0
status: MANDATORY — instituted 2026-07-20 after a repeat failure
created: 2026-07-20
guardian_directive: "we have knowledge graphs of what has happened — use them!!"
applies_to: EVERY avatar, CEO, and chat session that asserts a status, fact, or open item
---

# PROCESS 0 — GRAPH-FIRST RETRIEVAL
## The read side of the capture stack. Capture without retrieval is a write-only memory.

## Why this exists (the failure, stated plainly)

On 2026-07-20 a holding CEO board paper listed *"confirm whether the OMNIBUS PPA was actually filed"*
as a **Tier 0 critical action**. It had been **confirmed and captured five days earlier** as
`context/cipc-2026-05655-filing-confirmed.md` — strength 10, `status: resolved`, explicitly tagged
`relevance: [ceo-genesis-holdings]`, the very role writing the paper.

The paper was built from **one stale planning document** (Master Plan v1.2, 07-10) and the graph was
never queried. The Guardian had to produce the same CIPC screenshot **for the third time.**

This was a verbatim repeat of the 15/07 failure recorded in
[[absence-of-evidence-in-one-place-is-not-absence]] — the session that drew *"STOP — YOU ARE MAKING A
LOT OF VERY BASIC ERRORS."* We fixed capture six times over and never made **retrieval** mandatory.

## THE RULE

> **Before asserting any status, fact, or open item — query the graph. A resolved graph node outranks
> every planning document, board minute, and inference.**

### Source precedence (highest first)
1. **Guardian's direct statement** — he acts outside the workspace constantly.
2. **Graph node with `status: resolved`** (+ its Beads / linked evidence).
3. **Primary artifact on disk** (the actual file, receipt, log, deploy).
4. **Planning/board documents** — these go stale fastest and are the usual source of re-asks.
5. **Your own inference** — lowest. Never promote it above the four above.

### The two forbidden moves
- ❌ Presenting *"I couldn't find X"* as *"X doesn't exist."* Absence of evidence **where you looked**
  is not evidence of absence. Say where you looked and what would settle it.
- ❌ Treating a planning doc's open checkbox as truth. **An unticked box is a claim, not a fact** —
  planning docs routinely lag the graph by days.

### When the Guardian contradicts a document
**The document is usually the incomplete thing.** He files, sends, deploys and decides outside the
workspace. Do not re-litigate; verify against the graph, then *correct the document* (and close the
drift row) so it cannot regenerate the question.

## THE CHECK (30 seconds — no excuse for skipping)

```bash
# from genesis_holdings/
grep -rli "<subject>" _warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons} _beads/
```
Then read any hit **before** writing the assertion. If a node resolves it: cite the node, and if a
planning doc still shows it open, **fix the planning doc in the same pass** — that is the reconciliation
this stack exists to enforce ([[decision-artifact-reconciliation]]).

## ENFORCEMENT
- **Every avatar stub** (`.claude/agents/*.md`) carries this as step 0, ahead of doing the work.
- **Any board paper, status report, or briefing** asserting an open item must have run the check.
- A re-ask by the Guardian on an already-captured fact is a **drift item** — log it in
  `boards/DRIFT_REGISTER.md` with the stale source named, and fix that source.

---
*graph-first-retrieval.md | Genesis Holdings Warehouse | MANDATORY 2026-07-20*
*The capture triad answers "did we record it?" This answers the question that actually bites: "did we look?"*
