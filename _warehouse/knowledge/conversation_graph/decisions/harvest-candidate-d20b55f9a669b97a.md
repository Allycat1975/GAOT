---
name: harvest-candidate-d20b55f9a669b97a
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-08-27
source-session: [CLAUDE] 246218a7 2026-08-26
source-queue: QUEUE_2026-08-27_0600.md
status: pending-approval
---

# Harvest candidate (decision)

Done â€” both Round 5 blockers are resolved, and P00 is now genuinely ready to send. Here's what happened: ## Theorem 3a (Option 1) â€” fixed end-to-end The code confirmed the problem exactly as diagnosed: [resolver.py](../../AGORA/agora/market/resolver.py) computed `h = imbalance / remaining_hops` in value units and added it straight onto BT-denominated cost. I rescaled `_heuristic` to `routing_rate Ã— imbalance / max(1, remaining_hops)`, updated the docstrings with the admissibility argument, ...
