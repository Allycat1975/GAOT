---
name: openrig-meta-rig-declared
type: decision
tags: [openrig, meta-rig, harness, gaot, rig, architecture]
relevance: [ceo_genesis_holdings, ceo_platform_web3]
strength: 8
date: 2026-11-02
source: Guardian suggestion 2026-11-02 ("openrig - this is a potential meta-rig concept - which is what we are doing with our custom harnesses")
workspace: GIPF
status: active
related: [[gipf-modularity-mount-manifest]], [[gipf-lifecycle-control-plane]]
---

# Ruling — OpenRig is the mount, not a new framework

The Guardian's reading is correct and is now the architecture: our custom harnesses are already rigs.
A GAOT-1 manifest is a dispatch contract, `verify_run.py` is a verifier, `boundary_control.py` is a
boundary, `KERNEL_PINS.json` is a pin.

Guardian refinement, 2026-11-02: **the rig concept belongs to Phase 03 — Optimal Solution.** Once
intent is locked we are not choosing "which harness to run"; we are determining the optimal way to
achieve the locked intent, which may be an existing harness, a new one, or **parts of existing ones**.
That flexibility is the point. OpenRig is therefore a design-time composition surface, not an
execution-time mount:

- adapters declare `parts()` — dispatch, boundary, verify, pin, console, model_turn, code_agent,
  evidence_sink — with an honest status (`AVAILABLE` only when `probe()` reports real health,
  otherwise `DECLARED`);
- `openrig.compose(requirement)` returns a **plan** (selection `REUSE | EXTEND | FORK | INTEGRATE |
  BUILD_CUSTOM | COMPOSE`, parts, gaps, cost model `UNKNOWN` when unmeasured, plan digest), which the
  solution records as `harness_decision` for G3 to evaluate;
- a gap is not a hole — it becomes a costed `BUILD_CUSTOM` work unit, which is how building a custom
  harness stops being a leap of faith.

Status: **declared, not executing.** `rigs.openrig` is `mounted: false`; `probe()` reports
`available: false` and `dispatch` raises `NotMounted`. We do not simulate a rig that does not exist.
Mounted for real today: `gaot1` (execution, pin-verified) and `gaot-console` (read-only projection of
the Paperclip-derived repo).

Document: `GIPF/SPEC/OPENRIG-META-RIG.md`.

