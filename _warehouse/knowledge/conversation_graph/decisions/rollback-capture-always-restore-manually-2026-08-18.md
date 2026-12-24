---
name: rollback-capture-always-restore-manually-2026-08-18
description: GAOT-1 rollback policy — capture automatically on every unit, restore only by Guardian hand. Never automatic.
type: decision
tags: [gaot1, rollback, durability, containment, autonomous-operation, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, security_auditor, code_reviewer]
strength: 9
date: 2026-08-18
source: 2026-08-18 GAOT-1 durability wire-in
workspace: genesis_holdings
status: approved
related: [[scheduler-fires-battery-policy-kills-run-2026-08-15]], [[automation-success-requires-fresh-artifact-2026-08-15]]
binds:
  - _warehouse/tools/gaot1_durability/durability.py::MAX_FILES
  - _warehouse/tools/gaot1_durability/durability.py::BoundaryCapture
---

# Rollback: capture always, restore by hand. Never automatic.

The durability layer's `rollback_unit()` was built and tested but deliberately wired to no
trigger, with the choice left open as a policy question: should rollback fire on a boundary
violation, on a failed outcome, or never automatically?

**Guardian ruling 2026-08-18: never automatically.** Capture is taken on every unit; restoring is
a human act.

## Why

1. **A boundary violation already aborts the run, and the escaped files ARE the evidence.**
   Automatic rollback would destroy the single most valuable artifact of a containment failure —
   the record of exactly what got out and where it went. Preserve, then decide.

2. **Capture is not always available, and silent partial rollback is worse than none.** Proven
   live in GAOT-1 run 002: `groups/ip_access` exceeded the capture limits (2,000 files / 64MB /
   8MB per file) and logged `rollback: UNAVAILABLE`. An automatic trigger would therefore undo
   work on small boundaries and quietly fail to on large ones — the worst possible asymmetry,
   because it would look like a control while behaving inconsistently.

3. **A failed outcome is often diagnostic or salvageable.** Partial work explains why a unit
   failed. Discarding it automatically destroys the reason.

## The shape

Same asymmetry as a database backup: **take it always, restore deliberately.** The absence of a
capture is logged explicitly rather than passing silently, because a control that is absent must
be visibly absent.

## Applies to

Any Genesis runtime that can undo work autonomously — not only GAOT-1. The principle generalises:
**an autonomous system may be trusted to stop, and to record; it is not trusted to erase.**
