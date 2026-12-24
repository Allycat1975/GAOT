---
name: harvest-candidate-43ba1ec797d3d3d4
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

The index-drift tool is built, wired in, and â€” worth knowing â€” **it caught real drift the moment it went live.** **The script:** `_warehouse/tools/conversation_graph/check_index_sync.ps1`. Wired into `/harvest`'s Convert step, the conversation-harvester skill (now mandatory), and the daily extraction run â€” so this runs automatically going forward, not by anyone remembering to. **What it found on its first real run:** 22 files still unindexed, right after this morning's "fix." Root cause: t...
