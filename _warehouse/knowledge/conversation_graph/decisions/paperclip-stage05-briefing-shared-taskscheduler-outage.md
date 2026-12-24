---
name: paperclip-stage05-briefing-shared-taskscheduler-outage
type: decision
tags: [paperclip, stage-05, morning-briefing, task-scheduler, automation, outage, capture-infrastructure]
relevance: [ceo-genesis-holdings, senior-developer]
strength: 9
date: 2026-08-04
source-session: 8d718d0d
workspace: genesis_holdings
status: open
related: [[stage05-pass001-r1-r6-fully-executed]], [[harvest-automation-0600-and-harvest-command]], [[morning-briefing-r7-self-heal-fix]]
---

# Paperclip, Stage 05, and the Morning Briefing All Hit by the Same Task-Scheduler Bug

## The pattern, confirmed 31/07–04/08
Three separate pieces of scheduled automation share one root cause — a Windows Task Scheduler
environment bug (the same class of issue already diagnosed for Paperclip's launcher: a stripped
environment under Task Scheduler breaks tool resolution):

1. **Paperclip** — down for **10 consecutive morning briefings** as of 31/07 (started ~21/07), still
   down as of 03/08 when the Guardian noted "we got it working again but I don't know whether it's
   actually on Temenos or AGORA" — confusion persists about which VM actually hosts it.
2. **Stage 05** — the monthly self-improvement automation was due 08-01 against the same blocked
   launcher; the 31/07 briefing flagged this as "the real test of whether it holds this time." It
   fired 08-01 and **failed**, hitting the identical Task-Scheduler bug.
3. **The morning-briefing automation itself** — silently failed for two straight days, 08-01 and
   08-02 (the 08-03 briefing was the first to actually complete since 07-31). It then failed again
   on **08-04** with a **different, new root cause**: an org-level "Claude subscription access
   disabled" condition, distinct from the Task-Scheduler bug.

## Status
The fix diagnosed for Paperclip's launcher (reconstructing the full user+machine environment from
the registry, per `_warehouse/tools/paperclip_server/start_paperclip.ps1`) has been **applied in
only one of the three places** — Stage 05's own launcher and the briefing's scheduled task both
still carry the same class of exposure.

## Why this matters
This is the single largest capture/automation-reliability gap surfaced in this backlog: three
independent outages, one shared unresolved root cause, and only partial remediation. Directly
relevant to any leverage-prioritized to-do list — fixing the Task-Scheduler environment issue once,
properly, in the shared launcher pattern would very likely clear all three outages at once rather
than requiring three separate fixes.

## Guardian decision needed
Which VM (Temenos or AGORA) actually hosts Paperclip is itself unresolved as of 03/08 — a one-line
confirmation from the Guardian would close that ambiguity before further remediation work is spent
guessing at it.
