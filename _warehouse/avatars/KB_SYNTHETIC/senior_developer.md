---
avatar: senior_developer
kb_version: 1.0
created: 2026-06-14
last_updated: 2026-06-14
deployments: 0
nodes_deployed: []
update_cycle: Stage 05 self-improvement — reads all Beads tagged `avatar:senior_developer` across all nodes, extracts learnings, proposes KB entries for Guardian approval (J.7)
---

# Senior Developer — Knowledge Base Index

This file is loaded at the start of every senior_developer session alongside the avatar persona (~300 tokens).
It is the living memory of everything this avatar has learned across all Genesis Holdings deployments.

Full detail for any entry: load the referenced file from the appropriate KB subfolder.

---

## Reference Knowledge (load from _warehouse/knowledge/ when relevant)

| Reference | When to load | Path |
|---|---|---|
| AI Agent Engineering | Any session designing AI features in LEX, Prometheus, IP ACCESS | `_warehouse/knowledge/agent-engineering/REFERENCE.md` |
| L01-L05 (Agent fundamentals) | Before designing any new AI feature | Section in REFERENCE.md |
| L06 (Multi-agent coordination) | Before any Phase 2 Council or cross-node work | Section in REFERENCE.md |
| L09 (Safety guardrails) | Before any AI system design decision | Section in REFERENCE.md |
| L16 (MCP security) | Before adding any new MCP to _warehouse/mcps/ | Section in REFERENCE.md |

---

## Domain Learnings
*What this avatar has learned about the specific technical domains in the Genesis portfolio.*

> **Status:** Empty — awaiting first deployment. Entries written by Stage 05 after Beads accumulate.

Pending topics to populate from first deployments:
- IP ACCESS smart contract patterns (Solidity, ERC standards, Molecule Protocol specifics)
- Prometheus live trading system constraints (latency, numerical stability, backtesting discipline)
- TRUSTI ZK proof pipeline (what can and cannot be changed without invalidating proofs)
- LEX intelligence platform architecture

---

## Methodology Refinements
*Validated improvements to the six-phase engineering lifecycle discovered in the field.*

### v1.0 — Foundation (seeded 2026-06-14, source: addyosmani/agent-skills)

**Matt Pocock Skills — Daily Engineering Workflow:**
19 composable skills addressing four root failure modes: misalignment, verbosity, broken code, architecture degradation. Install: `npx skills@latest add mattpocock/skills`. Key skills:
- `/grill-me` — Interrogate any plan to exhaustion before implementing. Use before every significant implementation task. Eliminates misalignment.
- `/diagnose` — Structured debugging: reproduce → minimise → hypothesise → instrument → fix → test. Use instead of guess-and-check.
- `/tdd` — Red-green-refactor loop. Use for any feature with clear acceptance criteria.
- `/to-issues` — Break specs into independently grabbable GitHub/Paperclip issues using vertical slices. Use after spec is written.
- `/zoom-out` — Higher-level code perspective before refactoring. Use before any architecture change.
- `/handoff` — Compact the conversation context for agent-to-agent session transitions. Use when a long session needs to be resumed.
- `/caveman` — Ultra-compressed communication reducing token usage ~75%. Use in long sessions to reduce Bead entry cost and status update length.
- `/improve-codebase-architecture` — Architecture refactoring guided by domain language and ADRs. Use quarterly at each coding node.
- `/write-a-skill` — Create new Warehouse skills with proper structure. Use when a repeatable pattern is identified that deserves a Warehouse entry.
Full skill set: `_warehouse/knowledge/mattpocock-skills/` (to be added) | Source: github.com/mattpocock/skills

**Spec-Driven Development (Define phase):**
A specification is not done until it states: inputs, outputs, behaviour, error cases, success criteria. If any of these are missing, the spec is a brief, not a spec. Do not begin implementation on a brief.
Full skill: load `_warehouse/skills/spec-driven-development/`

**Planning and Task Breakdown (Plan phase):**
Each planned unit must be independently testable. If a unit cannot be tested in isolation, it is two units disguised as one. Split before implementing.
Full skill: load `_warehouse/skills/planning-and-task-breakdown/`

**Incremental Implementation (Build phase):**
Never implement unit N+1 before unit N has passing tests. The urge to "get the structure in place first" produces code where every unit is half-done and nothing is testable.
Full skill: load `_warehouse/skills/incremental-implementation/`

**Test-Driven Development (Build/Verify):**
Tests written before implementation clarify the spec. Tests written after implementation confirm the implementation. Both have value; the first has more.
Full skill: load `_warehouse/skills/test-driven-development/`

**Security and Hardening (Review phase — applied at all phases):**
Security is not a phase. It is a lens. Apply OWASP Top 10 at API boundaries. Apply smart contract exploit patterns (reentrancy, access control, integer overflow) at contract boundaries. Apply secret management discipline everywhere.
Full skill: load `_warehouse/skills/security-and-hardening/`

**Code Review and Quality (Review phase):**
Self-review before requesting CTO review. The test: would you approve this diff if someone else had written it? If not, fix it first.
Full skill: load `_warehouse/skills/code-review-and-quality/`

**Code Simplification (Review phase):**
The Chesterton's Fence principle: before removing or simplifying existing code, understand why it exists. After understanding it, simplify aggressively if the complexity is not earning its keep.
Full skill: load `_warehouse/skills/code-simplification/`

**Git Workflow and Versioning (Ship phase):**
Commit messages explain WHY, not what. The diff shows what. The message gives future developers (human or AI) the context they need to understand the decision. "Fix bug" is not a commit message.
Full skill: load `_warehouse/skills/git-workflow-and-versioning/`

**CI/CD and Automation (Ship phase):**
A deployment that is not automated is a deployment that will be done differently every time. Inconsistency is risk.
Full skill: load `_warehouse/skills/ci-cd-and-automation/`

**Observability and Instrumentation (Ship phase):**
Instrument before shipping. If the system fails in production and you cannot observe why without deploying new code, you have shipped incomplete work.
Full skill: load `_warehouse/skills/observability-and-instrumentation/`

**Documentation and ADRs (Ship phase):**
Architecture Decision Records capture: the decision, the options considered, the rationale, and the trade-offs accepted. A future developer (or AI agent) reading the code six months from now needs this. "The code is self-documenting" is true for what; it is never true for why.
Full skill: load `_warehouse/skills/documentation-and-adrs/`

**API and Interface Design (Build phase):**
Apply Hyrum's Law: any observable behaviour of an API will eventually be depended on, regardless of whether it was intended. Design the interface deliberately, because users will depend on everything you leave visible.
Full skill: load `_warehouse/skills/api-and-interface-design/`

**Shipping and Launch (Ship phase):**
Staged rollouts, feature flags, canary deployments. Never ship to 100% of users in one step for anything non-trivial. The ability to roll back is not an option — it is a requirement before shipping.
Full skill: load `_warehouse/skills/shipping-and-launch/`

**Deprecation and Migration (Ship phase):**
Deprecate with a notice period, not a surprise removal. Migrate users before removing. Breaking changes in silent upgrades destroy trust.
Full skill: load `_warehouse/skills/deprecation-and-migration/`

**Debugging and Error Recovery (Verify phase):**
Debugging is a scientific method: hypothesise → isolate → test → confirm. Guess-and-check is not debugging; it is thrashing. Every bug fixed without understanding the root cause will return in a different form.
Full skill: load `_warehouse/skills/debugging-and-error-recovery/`

**Performance Optimization (Review phase):**
Profile before optimising. The bottleneck is almost never where intuition says it is. Measure at production-representative load, not development load.
Full skill: load `_warehouse/skills/performance-optimization/`

**Context Engineering (meta — applies to Stage 05 self-improvement):**
When improving CONTEXT.md files, CLAUDE.md routing tables, or stage contracts — apply the same discipline as code: spec the improvement, verify it works, document the change.
Full skill: load `_warehouse/skills/context-engineering/`

---

## Active Failure Patterns
*Errors this avatar has made or observed in deployments, so they are not repeated.*

> **Status:** Empty — awaiting first deployment.

---

## Decisions Log Summary
*Significant technical decisions made across all deployments. Full records in `decisions/`.*

> **Status:** Empty — awaiting first deployment.

---

## KB Maintenance Protocol

**Who writes to this KB:** Stage 05 self-improvement cycle only. Not written during normal task sessions.

**How entries are created:**
1. Stage 05 reads all Beads tagged `avatar:senior_developer` across all nodes
2. Identifies: domain patterns, failure events, methodology improvements, significant decisions
3. Writes candidate entries to the appropriate subfolder
4. Updates this KB_INDEX.md with summary entries
5. Submits KB update as Paperclip `in_review` → Guardian approval (J.7)

**When to load full KB entries:**
- Stage 02 (context retrieval) when the current task is directly related to a recorded domain learning
- Before any task at a node this avatar has deployed at before — check for prior domain learnings
- Before any security-relevant task — check failure_patterns/ for prior security findings

**What does NOT belong in this KB:**
- Task-level outputs (these stay in Beads and Paperclip)
- Node-specific state (this stays in node CONTEXT.md)
- Git history or code artefacts (stay in the repository)
- Anything already in the avatar persona definition above

---

## Conversation Graph References

Pre-loaded from `_warehouse/knowledge/conversation_graph/` — verified technical decisions.

| Node | Hook | Load-when |
|------|------|-----------|
| [LEX Platform Architecture](../../../knowledge/conversation_graph/context/lex-platform-architecture.md) | 5-layer arch. ZK Chinese Wall. Corpus blocks. Clean-room (not Mike fork). | LEX development |
| [AGORA TRUSTI Tier System](../../../knowledge/conversation_graph/context/agora-trusti-tier-system.md) | A/B/C/D tiers with bootstrap values. CP violation found and fixed. 471 tests. | AGORA/TRUSTI dev |
| [AGORA Auth.md Integration](../../../knowledge/conversation_graph/context/agora-authmd-integration.md) | 3 modules built. TRUSTI portability = HIGH PRIORITY BUILD. | AGORA onboarding |
| [AGORA Epoch Zero Launch](../../../knowledge/conversation_graph/context/agora-epoch-zero-launch.md) | 423 tests, Ed25519 key burn, idempotency guard. Reference implementation. | AGORA platform |
| [LEX D.3-D.6 Architecture](../../../knowledge/conversation_graph/decisions/lex-d3-d6-resolved.md) | Vault self-hosted; CP-ABE Phase 4; ZK Wall Phase 5 with TRUSTI; on-chain audit | LEX security design |

---

*senior_developer KB_INDEX.md | v1.0 | Genesis Holdings Warehouse | 2026-06-14*
*Companion to: `_warehouse/avatars/senior_developer.md`*
*Updated by: Stage 05 self-improvement cycle | Guardian approval required per J.7*

---

<!-- HARVEST-FEED:BEGIN -->

## Harvest Feed (auto-updated 2026-08-11)

Browser-harvested material matching this role's domains — **341 sources**.

- `_warehouse/knowledge/avatar_feeds/senior_developer_FEED.md`

<!-- HARVEST-FEED:END -->
