---
name: morning-briefing-automation-live
type: decision
tags: [automation, governance, capture-infra, scheduling]
strength: 6
date: 2026-07-03
workspace: genesis_holdings
status: approved
approved: 2026-07-12 Guardian
source: harvest_convert.py from QUEUE_2026-07-04_0702.md
---

# Daily automated governance audit deployed — Windows Scheduled Task fires headless Claude Code at 7am Johannesburg time, single-pass, no subagents, diffs against prior day's briefing.

Built to directly answer why capture was failing without relying on manual runs: `morning_briefing_prompt.md` defines a self-contained audit (capture infra, arXiv chokepoint, IP ACCESS, Temenos/GENIE/Banking, FOREST, external workspaces) that a headless session executes as a single cheap pass, outputting to `genesis_holdings/boards/` (MORNING_BRIEFING_LATEST.md, dated copy, running log). Confirmed live and tested end-to-end: survives reboots, produces all four expected outputs, and completed a real test run successfully. This is now the standing mechanism for catching drift (like the capture-system failure above) before it goes stale for weeks.
