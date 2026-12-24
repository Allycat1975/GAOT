# SKILL: context-engineering
## The structure is the intelligence. The AI is the least important part.
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/context-engineering/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, used during Stage 05 self-improvement by all avatars

---

## WHAT THIS SKILL DOES

Improves the context files that govern agent behaviour: CLAUDE.md identity files, CONTEXT.md routing tables, stage contracts (stages/[N]/CONTEXT.md), KB_INDEX.md files, and Avatar persona definitions. Applies the same rigour to context engineering as to code or commercial plans.

**This is the meta-skill.** Every other skill produces outputs for users. This skill improves the agent itself.

---

## WHEN TO USE

- Stage 05 self-improvement cycle at any node
- When an agent is consistently misrouting tasks (CONTEXT.md routing table issue)
- When stage outputs are repeatedly failing quality gates (stage contract issue)
- When an avatar makes the same type of error repeatedly (persona definition gap)
- When KB_INDEX.md has grown stale or the highest-value learnings are not surfacing
- When a new Warehouse component is being designed (design the context files first)

---

## CONTEXT FILE HIERARCHY (Genesis)

```
Layer 0 — CLAUDE.md        Identity, authority, escalation triggers (≤800 tokens)
Layer 0+ — KB_INDEX.md     Avatar knowledge, lived learnings (≤300 tokens, loaded with Layer 0)
Layer 1 — CONTEXT.md       Task routing table (≤300 tokens)
Layer 2 — Stage contracts  Stage-specific inputs/process/outputs/gates (≤400 tokens each)
Layer 3 — Reference        Domain knowledge, prior research, specs (≤2,000 tokens total)
Layer 4 — Working artefact  Current session output (variable)
```

**Token budget is a hard constraint, not a guideline.** A CLAUDE.md over 800 tokens degrades agent performance. Measure token counts when editing context files.

---

## IMPROVEMENT PROCESS

### Step 1 — Diagnose
Read the Beads from this node (last 30 days minimum). Identify:
- Tasks that were misrouted (wrong stage, wrong skill, wrong avatar)
- Outputs that failed Stage 04 review gates more than once on the same issue type
- Escalations that should have been handled autonomously (over-escalation)
- Decisions made autonomously that should have been escalated (under-escalation)
- Questions the agent asked that the context should have pre-answered

### Step 2 — Root-cause to context layer
Map each failure to its root cause:
- Misrouting → CONTEXT.md routing table incomplete or ambiguous
- Stage output failure → Stage contract (inputs/process/outputs/gate) poorly specified
- Over/under-escalation → CLAUDE.md escalation triggers need calibration
- Repeated knowledge gaps → KB_INDEX.md missing relevant domain learning
- Persona drift → Avatar persona definition needs reinforcement of key principle

### Step 3 — Draft improvements
Write specific, minimal changes. Do not rewrite what is working. Target the failure point only.

For routing table improvements:
```markdown
## Before
| If task involves... | Route to |
| "research" | Stage 02 |

## After (more specific)
| If task involves... | Route to |
| "academic literature or prior art search" | Stage 02 → auto-research skill |
| "market/community trend research" | Stage 02 → last30days skill |
| "competitor product analysis" | Stage 02 → auto-research + last30days combined |
```

### Step 4 — Test before committing
For CONTEXT.md and stage contract changes: verify the improvement against the specific failure case before proposing it as a Warehouse update. Run the failing scenario mentally — does the improved context produce a different (better) outcome?

### Step 5 — Propose as Warehouse update
Submit the improvement to Paperclip `in_review` with:
- Which context file is changing
- What failure pattern it addresses (with Bead references)
- The specific change (before/after)
- Guardian approval requested (J.7)

---

## CONTEXT QUALITY RUBRIC

Score each context file against these criteria:

| Criterion | Question | Target |
|---|---|---|
| Clarity | Can a competent agent execute this without asking a single question? | Yes |
| Completeness | Does it cover all the task types this avatar will encounter? | Yes |
| Token efficiency | Is every word earning its place? | ≤ budget |
| Routing precision | Is every routing decision unambiguous? | Yes |
| Escalation calibration | Are escalation triggers neither too sensitive nor too permissive? | Calibrated |
| KB relevance | Does KB_INDEX.md surface the highest-value learnings? | Top 3-5 only |

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "The agent will figure it out." | Ambiguous context produces inconsistent outputs. The structure is the discipline. |
| "The CLAUDE.md is already detailed enough." | Detailed and precise are different. Redundant detail degrades. |
| "We can improve it after it fails again." | Failures in production are expensive. Stage 05 is the low-cost improvement cycle. |
| "Adding more context will help." | Adding context uses tokens that reduce reasoning capacity. Precise context beats comprehensive context. |

---

*context-engineering | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Used during Stage 05 self-improvement by all avatars.*
