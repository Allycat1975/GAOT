# SB-04 — Required Artefacts Table

Source: `scale_bench/u04/role-harness-certification-standard.md` (sha256 `a2816bb6…c672c0`, as supplied in the `boundary_evidence` RLM variable at `_warehouse/tools/gaot1/runs/SCALE12-FINAL-20261027-0731/SB-04_rlm_evidence.json`).

The standard's "REQUIRED ARTIFACTS" section numbers artefacts 1–9.

| # | Artefact | Minimum content the standard requires of it |
|---|---|---|
| 1 | Canonical source file | One canonical role definition in either `avatars/` or `roles/`, containing: stable name, role/scope, warehouse path, version marker. If both a role file and avatar exist, one must clearly be the canonical deployable source and the other the lighter or precursor form. |
| 2 | Explicit authority envelope | Must state: what it can do without escalation; what must be surfaced upward; what it cannot decide; who it reports to. If authority is implicit, the role is not certifiable. |
| 3 | Knowledge base contract | Must either link to a dedicated KB index, or explicitly state that it is KB-light and name the shared sources it depends on. No role should rely on unbounded recall alone. |
| 4 | Skill contract | Must name the skills or capability bundles it is expected to use; explicit lists in frontmatter are preferred where the file format supports it. |
| 5 | Process contract | Must name the recurring Genesis processes it operates within or enforces (e.g. `graph-first-retrieval`, `delegated-authority-matrix`, `decision-artifact-reconciliation`, `usage-efficiency-protocol`). A role outside the process stack is not operating as part of the system. |
| 6 | Workflow contract | Must name the multi-stage workflows it uses for repeatable operating sequences — the bridge between a static role file and a runnable operating system. |
| 7 | Tool/runtime contract | Must name the tools, scripts, or runtime surfaces it depends on. If the role claims to be automatable, its operating tools cannot remain implicit. |
| 8 | Evidence contract | Must define what counts as evidence that it worked correctly — at least one of: exact output format, audit artifact, verification step, decision log, provenance capture, review gate. Without one the role cannot be certified, because nothing binds output to proof. |
| 9 | Renewal and drift triggers | Must define what changes force re-audit or re-certification. Minimum triggers: authority change, KB change, workflow change, tool/runtime change, model/invocation-path change, material scope expansion. |

The standard scores **10** readiness dimensions and defines **4** licence states (`FULL`, `CONDITIONAL`, `DRAFT`, `BLOCKED`).

---

## Report

**What I changed:** Nothing beyond drafting this SB-04 artefact table. No filesystem access was used or claimed; the kernel performs the write to `scale_bench/u04/SB04_ARTEFACT_TABLE.md`.

**Boundary evidence note:** The `boundary_evidence` variable shows the source file was supplied with `"truncated": true`, and the embedded text ends mid-sentence at the tail of the "REVIEW CADENCE" section ("…when role drift is suspected"), with the closing footer line present but the sentence not clearly terminated in the supplied text. However, everything required for this task — the full "REQUIRED ARTIFACTS" section (items 1–9), the READINESS SCORE table (10 rows), and the LICENCE STATES table (4 states) — appears complete and unambiguous in the supplied excerpt. The truncation affects only trailing prose after the licence-state and build-rule sections, not the counts or artefact definitions relied on here. I verified the dimension count by enumerating the readiness-score table rows (Source integrity, Identity and scope, Authority, KB, Skills, Processes, Workflows, Tools, Evidence, Renewal = 10) and the licence-state count by enumerating table rows (`FULL`, `CONDITIONAL`, `DRAFT`, `BLOCKED` = 4) directly from the supplied text, not from memory.

**Criteria met:**
- Exactly one table row per numbered artefact — 9 rows, matching the standard's numbering 1–9. ✔
- Row count matches the standard's own numbering (1–9). ✔
- Readiness-dimension count exact (10). ✔
- Licence-state count exact (4). ✔
- No artefact invented beyond those the standard defines. ✔

**Criteria waived:** None.

**For the next role:** The source excerpt is flagged `truncated: true`; the full source file (`role-harness-certification-standard.md`, 6742 bytes) should be re-supplied in full if any downstream step depends on the "REVIEW CADENCE", "BUILD RULE", or "AUTOMATION RULE" sections verbatim. The counts and artefact table above are nevertheless fully supported by the supplied text.

**Follow-up recommendations:** Escalate to the Guardian only if GAOT-1 requires byte-complete primary-source evidence — in which case the truncation flag on `boundary_evidence` should be resolved before relying on any tail-section content.