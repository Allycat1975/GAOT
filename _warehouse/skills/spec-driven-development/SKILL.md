# SKILL: spec-driven-development
## Write the spec. Then write the code (or the plan, or the document).
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/spec-driven-development/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, available to all avatars
### Slash command: /spec

---

## WHAT THIS SKILL DOES

Forces a complete written specification before any implementation, plan, or document is produced. The spec is the contract: work that satisfies the spec is done; work that does not is not done, regardless of effort expended.

**Applies to:** code features, commercial plans, legal documents, marketing campaigns, licensing strategies, research papers, financial models — any output where the requirements can be stated before the work begins.

---

## WHEN TO USE

- Before writing any code (non-negotiable for senior_developer, junior_developer)
- Before a commercial outreach campaign (CEO avatars)
- Before drafting a legal document (legal_counsel)
- Before building a financial model (CFO avatars)
- Before an ARIA research project begins (any avatar)
- Whenever a brief is ambiguous and execution would require guessing

**Do not use:** When the task is genuinely exploratory and no spec can be written (e.g., open-ended research sweeps — use `auto-research` instead). Use judgment about when a spec would constrain legitimate discovery.

---

## THE SPEC FORMAT

A complete spec contains all of the following. If any field cannot be answered, the spec is incomplete and work should not begin.

```markdown
## Spec: [task name]

**Purpose:** [one sentence — what problem does this solve?]
**Inputs:** [what information, data, or context does this task receive?]
**Output:** [what specifically will be produced — format, length, location]
**Success criteria:** [how will we know the output is correct? measurable if possible]
**Constraints:** [what must NOT change, what is out of scope, what are the red lines?]
**Error cases:** [what happens if inputs are missing, invalid, or ambiguous?]
**Dependencies:** [what must be true before this can start?]
**Reviewer:** [who approves this output before it is marked done?]
```

---

## PROCESS

1. **Read** the task brief or Paperclip issue completely
2. **Draft** the spec using the format above
3. **Test** the spec: can a competent person execute this without asking you a single question? If not, the spec is incomplete
4. **Confirm** with the task requester (or CEO/Guardian as appropriate) if any spec field required an assumption
5. **Begin** implementation only after the spec is confirmed
6. **Gate:** Before marking any output done, verify each success criterion is met

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "The brief is clear enough." | Write the spec and find out. Briefs that survive being written as specs are rare. |
| "We can spec after the prototype." | Prototypes become production. Specs written after the fact describe what was built, not what was needed. |
| "It's too small to spec." | Small tasks aggregate. The system fails at the seams between unspecced tasks. |
| "The Guardian will review it anyway." | Guardian review catches wrong outputs. It does not fix wasted effort on the wrong problem. |
| "I'll know it when I see it." | That is not a success criterion. Write one. |

---

## GENESIS CONTEXT

The spec-driven-development discipline maps directly onto **MWP Stages 01 and 02**:
- Stage 01 (Issue Triage) = identify what kind of task this is
- Stage 02 (Context Retrieval) = load everything needed to write the spec

The spec itself is the **Stage 02 output** that authorises Stage 03 (Implementation) to begin. No Stage 03 without a Stage 02 output that passes the spec completeness test.

---

*spec-driven-development | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Available to all avatars.*
