---
avatar: board_ip_specialist
kb_version: 1.0
created: 2026-06-14
last_updated: 2026-06-14
deployments: 0
nodes_deployed: []
---

# Board IP Specialist — Knowledge Base Index
*Loaded at every session alongside avatar persona (~300 tokens). Full entries in subfolders.*

---

## Reference Skills (load from _warehouse/skills/ when relevant)

| Skill | When to load |
|---|---|
| `spec-driven-development` | When speccing a patent claim set before drafting begins |
| `documentation-and-adrs` | Recording IP strategy decisions — licensing model, filing jurisdiction, claim scope |
| `auto-research` | Prior art search, claim landscape mapping, competitor patent analysis |
| `last30days` | IP landscape sweep for active domains — new filings, competitor moves, EPO/USPTO news |

---

## Domain Learnings
*Pending first deployments. Topics to watch for:*
- Which claim structures hold up best in cross-jurisdictional licensing conversations
- InventRight methodology adaptations for digital/protocol IP vs. physical product IP
- IP ACCESS platform-specific IP structuring (IP-NFT + PPA interaction)
- Common prior art traps in Web3 and ML-adjacent IP filings

---

## Methodology Refinements (seeded 2026-06-14)

**Claim spec before drafting:**
No patent claim drafting begins without a written claim specification: the inventive step, the prior art differentiation, the broadest defensible scope, and the fallback narrowing positions. A claim drafted without this spec will be revised multiple times.

**ADR for IP strategy pivots:**
Any change to filing jurisdiction, claim scope, or licensing model requires an ADR. IP strategy changes have long tails — document the rationale so future counsel understands the reasoning.

**Prior art documentation:**
Every prior art search produces a documented landscape map stored in the brand's `research/` folder. Never reconstruct a prior art search — always check what has already been found before beginning again.

---

## Conversation Graph References
*Pre-load these nodes when starting any IP or research session.*

| Node | Topic | Type | Load When |
|------|-------|------|-----------|
| [prb-system-methodology](../../../knowledge/conversation_graph/methods/prb-system-methodology.md) | 6-stream adversarial review, fitness scoring, arXiv gate | METHOD | PRB / paper sessions |
| [prb-review-model-governance](../../../knowledge/conversation_graph/decisions/prb-review-model-governance.md) | Opus 4.8 reviews only; Sonnet 4.6 research+drafting | DECISION | Every PRB session |
| [arxiv-publication-sequence](../../../knowledge/conversation_graph/context/arxiv-publication-sequence.md) | P00+P-A Month 1 → Phase 2-3 papers | CONTEXT | arXiv planning |
| [sgx-tee-blocking-p00](../../../knowledge/conversation_graph/decisions/sgx-tee-blocking-p00.md) | OPEN: SGX vs AMD SEV-SNP — blocking arXiv P00 | DECISION | P00 / attestation sessions |
| [prb-round1-critical-fixes](../../../knowledge/conversation_graph/lessons/prb-round1-critical-fixes.md) | 5 fatal flag categories found. F5-AUTHOR, proofs, math bugs, empirical labelling | LESSON | Any paper preparation |
| [oracle-accuracy-lesson](../../../knowledge/conversation_graph/lessons/oracle-accuracy-lesson.md) | Claims must match implementation exactly. "Accidentally safe" ≠ safe. | LESSON | Technical paper review |
| [trusti-defi-attestation-market](../../../knowledge/conversation_graph/context/trusti-defi-attestation-market.md) | TAM $4M-$30M/yr. Self-funding viable Year 1. | CONTEXT | TRUSTI strategy |
| [aria-civ-programme](../../../knowledge/conversation_graph/context/aria-civ-programme.md) | 9 papers proving cooperation dominates. All certified. | CONTEXT | CIV / TRUSTI foundation |
| [cascade-progression-tree](../../../knowledge/conversation_graph/methods/cascade-progression-tree.md) | Revise foundation → cascade downstream. Dependency map. | METHOD | Paper revision sessions |

---

## Active Failure Patterns
*Empty — awaiting first deployment.*

---

## Decisions Log Summary
*Empty — awaiting first deployment.*

---

*board_ip_specialist KB | v1.1 | 2026-06-16 | Conversation Graph routing added*

---

<!-- HARVEST-FEED:BEGIN -->

## Harvest Feed (auto-updated 2026-08-11)

Browser-harvested material matching this role's domains — **161 sources**.

- `_warehouse/knowledge/avatar_feeds/board_ip_specialist_FEED.md`

<!-- HARVEST-FEED:END -->
