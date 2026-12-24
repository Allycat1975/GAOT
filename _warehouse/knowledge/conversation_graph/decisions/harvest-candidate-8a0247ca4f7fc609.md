---
name: harvest-candidate-8a0247ca4f7fc609
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-08-31
source-session: [CLAUDE] a91edcca 2026-08-31
source-queue: QUEUE_2026-08-31_0600.md
status: pending-approval
---

# Harvest candidate (decision)

Confirmed â€” and it's my defect: `chain.js` reads `deployed.productionRecord` (flat) while the seed script writes `deployed.contracts.productionRecord` (nested). I specified that shape only in U-ART-07's brief; U-ART-08's corpus never saw it. Before re-commissioning, let me find every other interface divergence so one revision fixes all of them.
