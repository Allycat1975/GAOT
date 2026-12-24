# ROLE HARNESS CERTIFICATION STANDARD
## The minimum package for a deployable, auditable, automatable Genesis role
### Created 2026-07-31 (ARIA University alignment pass)

---

## PURPOSE

This process defines what a Genesis role, avatar, or role-package must contain before we treat it as
an executable harness rather than just a prompt file. The aim is simple:

1. A role should route work correctly.
2. A role should operate inside a known authority envelope.
3. A role should be auditable, re-checkable, and upgradeable without relying on memory.

This is the Warehouse-side translation of the AI University insight that **the certificate cannot be
just a document**. The harness must define the live operating envelope, the evidence contract, and
the triggers for re-certification.

---

## CORE PRINCIPLE

**Readiness score is not licence state.**

- A role can score highly for richness or sophistication and still lack permission to operate.
- Authority to act comes from a **licence state** backed by explicit controls, not from prose quality.
- Therefore every role harness must be assessed on **two separate objects**:
  - **Harness readiness score** — how complete the package is.
  - **Licence state** — whether it is safe to deploy autonomously.

This prevents a beautiful but weakly-controlled role from being mistaken for a production-ready one.

---

## REQUIRED ARTIFACTS

For a role harness to be certifiable, it must have all of the following:

### 1. Canonical source file

One canonical role definition in either `avatars/` or `roles/`, with:

- stable name
- role/scope
- warehouse path
- version marker

If both a role file and avatar exist, one must clearly be the canonical deployable source and the
other the lighter or precursor form.

### 2. Explicit authority envelope

The harness must state:

- what it can do without escalation
- what must be surfaced upward
- what it cannot decide
- who it reports to

If authority is implicit, the role is **not certifiable**.

### 3. Knowledge base contract

The harness must either:

- link to a dedicated KB index, or
- explicitly state that it is KB-light and name the shared sources it depends on

No role should rely on unbounded recall alone.

### 4. Skill contract

The harness must name the skills or capability bundles it is expected to use. Prefer explicit lists
in frontmatter where the file format supports it.

### 5. Process contract

The harness must name the recurring Genesis processes it operates within or enforces, for example:

- `graph-first-retrieval`
- `delegated-authority-matrix`
- `decision-artifact-reconciliation`
- `usage-efficiency-protocol`

If a role is outside the process stack, it is not operating as part of the system.

### 6. Workflow contract

The harness must name the multi-stage workflows it uses for repeatable operating sequences. This is
the bridge between a static role file and a runnable operating system.

### 7. Tool/runtime contract

The harness must name the tools, scripts, or runtime surfaces it depends on. If the role claims to
be automatable, its operating tools cannot remain implicit.

### 8. Evidence contract

The harness must define what counts as evidence that it worked correctly. At minimum, specify one or
more of:

- exact output format
- audit artifact
- verification step
- decision log
- provenance capture
- review gate

Without an evidence contract, the role cannot be certified because nothing binds output to proof.

### 9. Renewal and drift triggers

The harness must define what changes force re-audit or re-certification. Minimum triggers:

- authority change
- KB change
- workflow change
- tool/runtime change
- model/invocation-path change
- material scope expansion

---

## READINESS SCORE

The readiness score is a structural completeness score, not a performance score.

Suggested dimensions for scoring:

| Dimension | Pass condition |
|---|---|
| Source integrity | canonical file + version/path present |
| Identity and scope | role/scope clearly stated |
| Authority | autonomous / escalate / cannot decide all present |
| KB | dedicated or explicit KB contract present |
| Skills | named skill contract present |
| Processes | at least one process explicitly linked |
| Workflows | at least one workflow explicitly linked |
| Tools | at least one tool/runtime dependency linked |
| Evidence | verification/audit/provenance contract present |
| Renewal | re-audit triggers stated or inheritable from workflow |

Score bands:

- `85-100` = structurally strong
- `60-84` = usable but incomplete
- `<60` = draft

Again: **score does not grant authority**.

---

## LICENCE STATES

Use the licence state to express deployability:

| State | Meaning | Minimum interpretation |
|---|---|---|
| `FULL` | safe for autonomous operation inside stated envelope | all critical controls present |
| `CONDITIONAL` | usable with restrictions or oversight | useful, but one or more control layers incomplete |
| `DRAFT` | informative only | not ready for autonomous deployment |
| `BLOCKED` | cannot be trusted as a harness | missing authority or canonical routing integrity |

Critical controls for `FULL`:

- explicit authority envelope
- KB contract
- skill contract
- process contract
- workflow contract
- tool/runtime contract
- evidence contract

If any critical control is absent, the role cannot be `FULL` regardless of how polished the prose is.

---

## BUILD RULE

When creating or upgrading a role harness:

1. Start with the canonical source file.
2. Attach KB, skills, processes, workflows, and tools explicitly.
3. Define evidence and renewal triggers.
4. Run the harness audit.
5. Assign readiness score and licence state separately.
6. Only then deploy or automate it.

Use:

- `_warehouse/workflows/role-harness-build-and-certify.md`
- `_warehouse/workflows/role-harness-audit-and-upgrade.md`
- `_warehouse/tools/role_harness_audit.py`

---

## AUTOMATION RULE

Any browser-triggered, scheduled, or unattended role run should read from the certified harness
surface only. In practice this means the automation layer should depend on explicit role metadata and
linked workflows, not on ad hoc chat instructions.

If the harness is `DRAFT` or `BLOCKED`, it should not be promoted into unattended automation.

---

## REVIEW CADENCE

Run this process:

- when a new role is created
- when a role is promoted from `roles/` to `avatars/`
- before a role is deployed into unattended automation
- after any material scope or tool change
- during Stage 05 self-improvement when role drift is suspected

---
*role-harness-certification-standard.md | `_warehouse/processes/` | Created 2026-07-31 | Separates harness readiness from licence state so automation does not outrun controls.*
