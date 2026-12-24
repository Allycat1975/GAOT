# ROLE HARNESS AUDIT AND UPGRADE
## Multi-stage workflow for scoring current role packages and closing certifiability gaps
### Created 2026-07-31

---

## PURPOSE

Use this workflow when a role already exists but may be incomplete, drifted, or not yet ready for
automation.

---

## INPUTS

- target role(s) or the whole Warehouse
- current audit output
- desired target state (`FULL`, `CONDITIONAL`, or `DRAFT`)

---

## STAGES

### Stage 1 — Scan the current surface

Run:

```powershell
python _warehouse/tools/role_harness_audit.py
```

Collect:

- readiness score
- licence state
- missing controls
- counterpart presence (role/avatar pairing)

### Stage 2 — Classify the gaps

Classify missing items into four buckets:

- foundation gaps
  - no canonical source, weak scope, missing version
- control gaps
  - no authority envelope, no escalation model, no renewal triggers
- operating-stack gaps
  - missing KB, skills, processes, workflows, or tools
- evidence gaps
  - no audit artifact, no verification rule, no provenance contract

### Stage 3 — Close the highest-leverage gaps first

Recommended order:

1. authority envelope
2. KB contract
3. workflow contract
4. tool/runtime contract
5. evidence contract
6. counterpart promotion (`roles/` → `avatars/`) where needed

### Stage 4 — Re-run the audit

After edits, run the scanner again and confirm:

- score moved upward
- missing controls reduced
- licence state improved only when justified

### Stage 5 — Decide deployability

Interpret the result conservatively:

- `FULL` = deployable inside the stated envelope
- `CONDITIONAL` = deployable only with named restrictions
- `DRAFT` = useful reference, not automatable
- `BLOCKED` = repair routing/authority before use

### Stage 6 — Record the decision

Record:

- what changed
- why the new state is justified
- what still blocks `FULL`

If the role will be automated, route follow-on work to the runtime layer next rather than leaving the
decision implicit.

---

## DONE WHEN

- the current state is measured
- the gaps are grouped, not guessed
- the high-leverage fixes are applied
- the audit is re-run
- the role's deployability is explicit

---
*role-harness-audit-and-upgrade.md | `_warehouse/workflows/` | Created 2026-07-31 | Upgrade loop for existing roles and avatars.*
