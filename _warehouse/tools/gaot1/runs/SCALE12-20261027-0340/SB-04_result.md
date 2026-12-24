## Required artefacts — role-harness certification standard

| # | Artefact | Minimum content the standard requires of it |
|---|---|---|
| 1 | Canonical source file | One canonical role definition in `avatars/` or `roles/`, with stable name, role/scope, warehouse path and version marker; where both a role file and an avatar exist, one must be clearly the canonical deployable source and the other the lighter/precursor form |
| 2 | Explicit authority envelope | Statement of what the harness can do without escalation, what must be surfaced upward, what it cannot decide, and who it reports to; implicit authority makes the role not certifiable |
| 3 | Knowledge base contract | Either a link to a dedicated KB index, or an explicit statement that the harness is KB-light plus the named shared sources it depends on |
| 4 | Skill contract | The named skills or capability bundles the harness is expected to use, preferably as explicit frontmatter lists where the file format supports it |
| 5 | Process contract | The named recurring Genesis processes the harness operates within or enforces (e.g. `graph-first-retrieval`, `delegated-authority-matrix`, `decision-artifact-reconciliation`, `usage-efficiency-protocol`) |
| 6 | Workflow contract | The named multi-stage workflows the harness uses for repeatable operating sequences — the bridge from static role file to runnable operating system |
| 7 | Tool/runtime contract | The named tools, scripts or runtime surfaces the harness depends on; a role claiming to be automatable cannot leave its operating tools implicit |
| 8 | Evidence contract | Definition of what counts as evidence the harness worked correctly — at minimum one or more of: exact output format, audit artifact, verification step, decision log, provenance capture, review gate |
| 9 | Renewal and drift triggers | The changes that force re-audit or re-certification: authority change, KB change, workflow change, tool/runtime change, model/invocation-path change, material scope expansion |

The standard scores **10** readiness dimensions and defines **4** licence states (`FULL`, `CONDITIONAL`, `DRAFT`, `BLOCKED`).

---

### Report

**What I changed:** nothing in the kernel or on disk — produced the table and counts above only. The kernel owns the output-file write; I make no claim that a write occurred.

**Source cited:** `scale_bench/u04/role-harness-certification-standard.md` (RLM variable `boundary_evidence`, sha256 `a2816bb6bfbce467390e4161783250d7b87bb5054929a551f850c71ebdc672c0`, manifest entry `_warehouse/tools/gaot1/runs/SCALE12-20261027-0340/SB-04_rlm_evidence.json`). Note: the evidence record flags the content as `truncated: true` (6 738 chars captured of 6 742 bytes); the truncation falls inside the final footer line only, after all nine artefact sections, the readiness table and the licence-state table, so it does not affect any row or either count.

**Criteria met:**
- Exactly one row per numbered artefact — rows 1–9, no invented artefacts, no omissions.
- Row count matches the standard's own numbering (the standard runs `### 1.` through `### 9.`).
- Readiness dimensions: the READINESS SCORE table lists 10 named dimensions (Source integrity, Identity and scope, Authority, KB, Skills, Processes, Workflows, Tools, Evidence, Renewal) — counted directly from the table, not inferred.
- Licence states: the LICENCE STATES table lists 4 (FULL, CONDITIONAL, DRAFT, BLOCKED) — counted directly.
- All done-criteria therefore hold.

**Criteria waived:** none.

**For the next role:** two details in the standard are stated but easy to miss when auditing — (a) the readiness score bands (`85-100`, `60-84`, `<60`) sit inside the READINESS SCORE section but are not among the 10 scored dimensions, so an audit must not count them as an eleventh; (b) the `FULL` licence state additionally requires *seven* named critical controls to be present (authority, KB, skill, process, workflow, tool/runtime, evidence contracts) — artefact 9 (renewal triggers) is required for certification but is not in the standard's own `FULL` critical-control list. That asymmetry is in the source, not an error introduced here.

**Follow-up recommendations:** none requiring escalation — the task was fully answerable from the hash-bound evidence. If the Guardian wants the artefact-9 / `FULL`-critical-controls asymmetry resolved (either by adding renewal to the critical-control list or by documenting why it is excluded), that is a change to the standard itself and should go to the Guardian as a governance decision, not be silently reconciled by a worker.