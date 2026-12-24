---
name: j3-j7-operational-defaults
type: decision
tags: [aria, council, beads, stage-05, warehouse, governance, defaults]
relevance: [ceo_genesis_holdings, ceo_startup_specialist, company_secretary, cfo_portfolio]
strength: 8
date: 2026-05-16
source-session: genesis_holdings-architecture
workspace: genesis_holdings
status: resolved
related: [[j2-paperclip-company-structure]], [[aria-tier-research-definitions]]
---

# J.3–J.7 — Operational Defaults Applied

## J.3 — ARIA Tier 2 Metric Framework
**Status: DEFERRED to Phase 2.**
Each domain needs its own measurable metric before AutoResearch can run. Examples: `claim_novelty_score` (IP), `addressable_market_confidence` (market research). No AutoResearch loop may run without an approved metric. Guardian must approve per domain before Phase 2 activation.

## J.4 — LLM Council Model Selection
**Status: DEFERRED to Phase 2.**
Recommended: OpenRouter (Claude Sonnet + GPT-4o + Gemini Pro). Phase 1 pilot option: Claude-only Council (3 instances, different system prompts). Decision deferred until Phase 1 is stable.

## J.5 — Beads Aggregation
**Default: Manual Phase 0–1, automated Phase 2+.**
`aggregate_beads.py` run manually by Guardian or Stage 05. Automated Paperclip Routines deferred until Phase 2. Reason: understand Beads volume and structure manually before automating.

## J.6 — Stage 05 Frequency
**Default: Weekly schedule + event-triggered.**
Baseline: weekly at each Company level. Event-trigger: fire immediately after any Level 2/3 decision or Guardian-flagged event.

## J.7 — Warehouse Update Authority
**Default: All Warehouse updates require Guardian approval. No exceptions through Phase 3.**
Exception carved out (2026-06-14): Stage 05 KB additions to Avatar KB_INDEX.md are autonomous. KB_INDEX structure changes require Guardian review.
