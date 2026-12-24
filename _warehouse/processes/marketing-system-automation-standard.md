# Marketing System Automation Standard

## Purpose

Use this process to turn a marketing bottleneck into a repeatable AI-assisted system without losing human judgment, brand quality, data integrity, or relationship control.

Primary skill: `_warehouse/skills/marketing-system-automation/SKILL.md`.

## Required Sequence

1. Name the economic bottleneck.
2. Map it to RACE: Reach, Acquire, Close, or Expand.
3. Pick the relevant function: creative, personalized copy, speed-to-lead, tracking/dashboard, or follow-up.
4. Write the current human SOP.
5. Prototype as a prompt.
6. Convert repeated work into a skill.
7. Test on a small batch.
8. Add review and stop conditions.
9. Promote to a local loop only after reliability is proven.
10. Promote to a cloud routine only after secrets, triggers, logging, and ownership are clear.

## Review Gates

Use human review before:

- external send
- paid spend
- platform publish
- public claim
- brand-defining creative
- legal, privacy, or data-sensitive action
- client/prospect relationship moment

Use `_warehouse/skills/creative-quality-gate/SKILL.md` for creative, copy, video, web, or dashboard outputs.

## Required Spec

```text
MARKETING SYSTEM SPEC
Source bottleneck:
RACE stage:
Function:
Owner:
Human SOP:
Inputs:
Outputs:
Prompt prototype:
Skill boundary:
Loop trigger:
Routine trigger:
Review gate:
Stop conditions:
Data/PII constraints:
Error logging:
Scale gate:
```

## Promotion Criteria

Prompt -> skill:
- The task repeats.
- Inputs and outputs are stable.
- The human SOP is known.

Skill -> loop:
- The skill succeeds on representative small batches.
- Failure cases are documented.
- A human review or stop condition exists.

Loop -> routine:
- The trigger is stable.
- Required credentials are provisioned safely.
- Errors are visible to an owner.
- The routine does not need local filesystem state.
- The action is safe to run unattended.

## Stop Conditions

Stop and escalate if:

- the automation would invent or approve claims
- a prospect/client asks to stop
- lead data may be non-compliant
- the process requires budget or production infrastructure
- the output quality cannot be scored
- the same error occurs three times
- the process appears to automate a relationship, not a task
