---
name: harvest-candidate-763baef8d22360bf
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-08-27
source-session: [CLAUDE] 5c1ecbc1 2026-08-26
source-queue: QUEUE_2026-08-27_0600.md
status: pending-approval
---

# Harvest candidate (decision)

**Paperclip is back GREEN.** Confirmed live: `HTTP 200`, port 3100 listening (PID 10788), scheduled task `Ready` / `LastResult 0`, and â€” importantly â€” the task points at the **patched** launcher. The fix was the `tsx: not found` PATH problem: the script now reconstructs the full Machine+User environment from the registry and calls `pnpm.cmd` by absolute path, so it works under Task Scheduler's stripped environment. It booted cleanly at 11:21 and is serving company data again. **Live Bead agg...
