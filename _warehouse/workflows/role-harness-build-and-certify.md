# ROLE HARNESS BUILD AND CERTIFY
## Multi-stage workflow for turning a role concept into a deployable Genesis harness
### Created 2026-07-31

---

## PURPOSE

Use this workflow when a role must move from idea or loose prompt into a certifiable operating
harness that can later support automation.

This workflow implements the standard in:

- `_warehouse/processes/role-harness-certification-standard.md`

---

## INPUTS

- target role or avatar name
- intended deployment scope
- owner / reporting line
- relevant KB sources
- required skills
- required processes
- runtime tools or integrations

---

## STAGES

### Stage 1 — Establish the canonical source

Create or confirm the primary file in `roles/` or `avatars/`.

Must define:

- stable name
- role
- scope
- version
- warehouse path

Output:

- canonical role source confirmed

### Stage 2 — Define the authority envelope

Write the minimum action model:

- can act autonomously
- must escalate
- cannot decide
- reports to

Output:

- explicit authority envelope

### Stage 3 — Attach the knowledge contract

Link the role to:

- a dedicated KB index, or
- the named shared knowledge surfaces it depends on

Output:

- KB contract attached

### Stage 4 — Attach the operating stack

Name the:

- required skills
- required processes
- required workflows
- required tools/runtime surfaces

Output:

- explicit operating stack

### Stage 5 — Define the evidence contract

Specify how correct operation will be evidenced. Prefer concrete artifacts:

- forced output formats
- logs
- audit trails
- captured files read
- review rubric
- pass/fail checks

Output:

- evidence contract

### Stage 6 — Define renewal triggers

List what forces re-audit:

- authority shift
- KB change
- workflow change
- tool/runtime change
- model path change
- scope expansion

Output:

- renewal trigger set

### Stage 7 — Audit the harness

Run:

```powershell
python _warehouse/tools/role_harness_audit.py
```

Review the target role's:

- readiness score
- licence state
- missing controls

Output:

- baseline audit result

### Stage 8 — Assign licence state and deployability

Use the audit result to assign:

- `FULL`
- `CONDITIONAL`
- `DRAFT`
- `BLOCKED`

Only `FULL` or consciously-restricted `CONDITIONAL` roles should be promoted into automated or
scheduled operation.

Output:

- deployability decision

---

## DONE WHEN

- the role has a canonical source
- the authority envelope is explicit
- KB, skills, processes, workflows, and tools are linked
- evidence and renewal rules are written
- the audit has been run
- readiness score and licence state are recorded separately

---
*role-harness-build-and-certify.md | `_warehouse/workflows/` | Created 2026-07-31 | Build path from role concept to certifiable harness.*
