---
name: harvest-candidate-6af03a672e3b4879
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

Both confirmed, and one is serious: - **`personaFor` is broken.** It calls `PERSONAS.find()` with a callback returning a *Promise* â€” always truthy, so it returns the first persona every time. Every address in the UI is labelled "Ada Mbeki", including the Collector who bought the carve-out and both backers. That's precisely the misleading-display class the FOREST audit flagged. - **Offers are hardcoded** to `{active: false}` in `chain.js` â€” a direct breach of the data-honesty rule â€” and the...
