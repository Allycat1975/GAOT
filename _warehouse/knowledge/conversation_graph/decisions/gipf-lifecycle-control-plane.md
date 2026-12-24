---
name: gipf-lifecycle-control-plane
type: decision
tags: [gipf, gaot, architecture, lifecycle, governance, build]
relevance: [ceo_genesis_holdings, ceo_platform_web3, security_auditor]
strength: 9
date: 2026-11-02
source: Guardian mandate 2026-11-02 + Genesis Intent-to-Production Framework (GIPF) v2.0
workspace: GIPF
status: active
related: [[gipf-modularity-mount-manifest]], [[openrig-meta-rig-declared]]
---

# Ruling — GIPF is a control plane above GAOT, not a replacement for it

The Guardian directed execution of the GIPF build on 2026-11-02. The CEO read-in is
`C:/Users/Laurien/Downloads/GIPF/docs/CEO-READIN.md`.

Decisions taken under that mandate:

- **D-001** GIPF governs intent → retirement. GAOT remains the execution rig, mounted through an
  adapter. Paperclip is not forked and its console is not re-implemented.
- **D-002** One source of truth per artefact. Governance documents and the PRD are copied into
  `SPEC/`; the GAOT-1 kernel is mounted by path and verified by pin, never copied — a second copy of
  `runner.py` would silently diverge from the product.
  **Guardian, 2026-11-02: a merge back with GAOT is likely.** The divergence risk is therefore capped
  in both directions: exactly one adapter file per harness under `gipf/rig/adapters/`, no GIPF module
  imports a harness internals, and the kernel boundary is pin-verified. At merge time the adapters
  move into GAOT (or GAOT exposes the same verbs and the adapter is deleted) — either way it is a
  manifest edit and no lifecycle code moves.
- **D-003** Runtime is Python 3.13 stdlib with no build step (kernel and JARVIS are Python; the
  Paperclip TS toolchain does not run reliably on this host).
- **D-004** Canonical state is append-only, content-addressed JSON: one file per version, sha256 over
  canonical JSON, LOCKED documents amended by version+1, derived index rebuildable.
- **D-007** Truth rules enforced in code: `NOT_RUN` is never `PASS`, `NOT_MEASURED` is never `0`,
  claimed state never satisfies a gate.
- **D-009** Release profile G-L (governed local). G-T and G-E are not claimed.

**Explicitly not done:** no live model dispatch, no OpenRig executing backend, no external
anchoring, no multi-tenant isolation, no migration off the file store. These are stated in the
read-in rather than implied away.
