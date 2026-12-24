---
name: harvest-candidate-89c12cadfe83bb37
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-08-27
source-session: [CLAUDE] 6660d9dc 2026-08-26
source-queue: QUEUE_2026-08-27_0600.md
status: pending-approval
---

# Harvest candidate (decision)

**Protocol 1 is live and proven** â€” I built it directly rather than delegating, because "prove the hook actually fires" matters more than usual here: a `PostToolUse` hook on `.claude/settings.json` now runs the instant any agent writes or edits a knowledge-graph node file. If it creates drift, the check runs immediately and the result gets injected straight back into that same turn â€” the agent finds out before it moves on, not at the next `/harvest`. I proved this with a real sentinel test (...
