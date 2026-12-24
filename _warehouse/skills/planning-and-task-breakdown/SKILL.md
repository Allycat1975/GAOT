# SKILL: planning-and-task-breakdown
## Decompose before executing. One unit, one test, one output.
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/planning-and-task-breakdown/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, available to all avatars
### Slash command: /plan

---

## WHAT THIS SKILL DOES

Decomposes any goal into the smallest set of independently executable, independently testable units of work — then sequences them correctly. The output is a plan that can be directly converted into Paperclip issues and micro-components.

---

## WHEN TO USE

- After a spec is written and before implementation begins
- When a Paperclip issue needs to be broken into sub-issues
- When a phase plan needs converting into a sprint
- When a large task is taking longer than expected and needs diagnosis
- When multiple avatars need to work in parallel without stepping on each other

---

## DECOMPOSITION RULES

**Rule 1 — One unit, one thing:**
Each planned unit has exactly one input, one process, one output. If a unit has two outputs, it is two units. If a unit requires two decisions, it is two units. Split until each unit is atomic.

**Rule 2 — Each unit must be independently testable:**
If you cannot write a test (or a review criterion) for a unit in isolation, it is not yet atomic. Keep splitting.

**Rule 3 — Dependencies go in the sequence:**
If Unit B requires Unit A's output, sequence them. If Units B and C are both independent of A's output, they can run in parallel. Identify all dependencies before sequencing.

**Rule 4 — Estimate honestly:**
Each unit gets a time estimate. If the total estimate conflicts with the available time, surface the conflict to the CEO/Guardian before starting. Do not absorb scope silently.

---

## THE BREAKDOWN FORMAT

```markdown
## Plan: [goal name]
**Spec reference:** [link to spec]
**Total estimated effort:** [X hours / Y sessions]

### Unit 1: [name]
- Input: [what this unit receives]
- Process: [what it does]
- Output: [what it produces]
- Test/review: [how we know it is done]
- Estimate: [time]
- Depends on: [none / Unit N]
- Paperclip issue: [IPA-XXX or TBD]

### Unit 2: [name]
[same structure]
```

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "Planning takes time we don't have." | Unplanned execution takes more time. The plan is the shortcut. |
| "It's one task, I'll just do it." | "One task" that takes 3 days is three tasks that were never separated. |
| "The sequence will become clear as we go." | Sequence surprises mid-execution are scope changes. Discover them in the plan. |
| "I can hold the plan in my head." | Across sessions and Beads, you cannot. Write it down. |

---

## GENESIS CONTEXT

This skill produces the **Paperclip issue structure** for any initiative:
- The goal = Paperclip Milestone
- Each unit = Paperclip Issue (micro-component)
- The sequence = Issue dependency order in Paperclip
- Parallel units = Issues assigned concurrently to different agents

The breakdown output lives as a PLAN.md in the relevant MWP Stage 01 output folder and drives Paperclip issue creation.

---

*planning-and-task-breakdown | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Available to all avatars.*
