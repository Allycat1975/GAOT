---
name: gaot1-licence-gate-live-first-dispatch
type: decision
tags: [gaot-1, licence-gate, autonomous-operation, work-unit, dispatch-control, security-auditor, ceo_daily_bread, ceo_platform_web3, usage-telemetry]
relevance: [ceo_genesis_holdings, senior_developer, security_auditor, chief_information_officer]
strength: 9
date: 2026-08-17
source-session: b6ca30bd-2b39-4dc5-8025-703064a2ef76
workspace: genesis_holdings
status: resolved
related: [[scheduler-fires-battery-policy-kills-run-2026-08-15]]
---

# GAOT-1: licence gate proved itself as a runtime control, not a document, on first dispatch

Guardian approved a bounded build-and-test: "cap usage for this test at what can be used in one
claude session" plus a request to know actual cost per task so output can be compared to price.
This became **GAOT-1**, the first live run of a WorkUnit dispatcher gated by each avatar's
licence state.

## What happened on first dispatch

```
WU-01 security_auditor   licence_state BLOCKED     -> REFUSED at dispatch
WU-02 ceo_daily_bread     licence_state CONDITIONAL -> REFUSED at dispatch
WU-03 ceo_platform_web3   licence_state FULL        -> dispatched
```

`security_auditor` had been treated as blocked only because a human remembered to keep it out of
rotation. This run was the first time the runtime itself refused it — the licence state is now
enforced at dispatch, not just recorded. A `CONDITIONAL` role (`ceo_daily_bread`) was refused for
lacking a required precondition rather than silently running degraded.

## Cost-per-task now exact, not apportioned

Each GAOT-1 WorkUnit runs as its own headless session, so one Claude Code JSONL transcript maps to
exactly one WorkUnit. The `usage` object present on every assistant message in that transcript is
ground truth — token cost per task is measured directly, not estimated by splitting a shared
session. This answers the Guardian's original question (compare output to price) as a byproduct of
building the dispatcher, and separately gave a natural session-end signal: 266 observed sessions
were used to establish the token-telemetry baseline before the cap discussion, and the live run
itself started at 9.3% of the GAOT-1 session-token share with full headroom.

## Why this matters going forward

This is the first evidence that Genesis's licence-state model (roles marked FULL / CONDITIONAL /
BLOCKED) is a live gate rather than a policy statement — the same class of gap that the Paperclip
retirement and the Genesis Mycelium walking-skeleton work has been closing generally. Any future
WorkUnit-style dispatcher should assume the licence check happens *before* spend, exactly as it
did here.
