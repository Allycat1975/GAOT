---
name: gipf-gaot-integration-findings
type: decision
tags: [gipf, gaot, integration, roles, licences, evidence, verification]
relevance: [ceo_genesis_holdings, security_auditor, ceo_platform_web3]
strength: 8
date: 2026-11-02
source: First real GIPF→GAOT-1 kernel run (RUN-20261102-203018) executed under Guardian mandate "test it FULLY"
workspace: GIPF
status: active
related: [[gipf-lifecycle-control-plane]], [[openrig-meta-rig-declared]]
---

# Findings — the first real GIPF→kernel run

GIPF handed one governed work unit to the GAOT-1 kernel and followed it through execution,
collection and independent verification. Outcome: `completed_unaided`, keyed ledger,
4,156 measured tokens, artefact inside its boundary, `verify_run.py` **PASS** with no missing
conditions.

Five refusals on the way were all the kernel doing its job, and each one is now a rule:

1. **Owner.** A default route is refused without an explicit `expected_owner`. A run nobody owns is a
   run nobody is answerable for. The GIPF contract must name it.
2. **Licence.** Two role vocabularies exist and are not the same thing: GIPF's abstract roles
   (`worker`, `operator`, `critic`, `guardian`) and the portfolio's certified role ids
   (`ceo_genesis_holdings`, `code_reviewer`, …). The kernel dispatches on the **certified** role and
   its licence gate refuses anything absent from the register — `worker` is not in it. The execution
   contract therefore carries both: `role` for GIPF, `scope.harness_role` for the kernel.
3. **Boundary contamination.** A boundary that already contains the output file is refused
   (`boundary_self_contaminated`): a pre-existing artefact is never evidence that this run wrote it.
   One boundary per run.
4. **Anchor fork.** The kernel anchors `(run_id, phase)` and refuses a second head for the same id, so
   run ids must be globally unique — a per-store sequence forks against anchored history.
5. **Escalation is not completion.** A unit that asks a question and is then answered still records
   `escalated`, not `completed_unaided`. Questions block the completion gate by design.

**The substantive finding:** the kernel's output-contract check is *structural*. On the first run the
worker wrote a plausible, well-formatted document that invented a different lifecycle ("Governance,
Identity, Planning, Finance"). The contract check passed it. Only GIPF's acceptance verification —
against the intent's named criteria — can catch that, and it can only catch it if the criteria name
concrete strings. Content truth is not the rig's job; it is the verification layer's.

**Open gap, stated rather than papered over:** `procedure_compliance` cannot pass while the rig
records unit-level evidence and no per-step receipts. Until the rig emits step receipts, a procedural
graph with per-step evidence obligations is unsatisfiable — and GIPF refuses to call that compliant.
