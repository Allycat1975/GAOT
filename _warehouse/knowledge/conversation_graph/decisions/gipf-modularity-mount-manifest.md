---
name: gipf-modularity-mount-manifest
type: decision
tags: [gipf, modularity, architecture, swap-surface, mount]
relevance: [ceo_genesis_holdings, ceo_platform_web3]
strength: 8
date: 2026-11-02
source: Guardian mandate 2026-11-02 ("modular so that we can swap out sections or components at will")
workspace: GIPF
status: active
related: [[gipf-lifecycle-control-plane]], [[openrig-meta-rig-declared]]
---

# Ruling — modularity is one manifest, not an intention

The Guardian's requirement was that GIPF stay modular enough to swap sections out as the tech
landscape moves. A layered design does not achieve that on its own; a *resolved indirection* does.

`GIPF/mount.json` declares every lifecycle component (slot) and every execution harness (rig) with
its implementation path, version and the functions it must provide. Callers resolve through
`gipf.registry.slot(name)` / `rig(name)`; nothing imports a concrete implementation. `registry.status()`
is served at `GET /v1/mounts` and rendered in the console, so the mount table shown is what is
actually importable — not what the documentation claims.

Consequences accepted:

- Adding a field to a lifecycle object is one entry in `gipf/objects.SCHEMAS`.
- Replacing the gate engine, evidence store or harness is a manifest edit plus a module that
  satisfies the declared `provides` list. A slot that does not satisfy it reports `NotMounted`
  rather than failing late.
- If swapping a component ever requires editing a gate, the seam has leaked and the adapter is at
  fault — not the contract.
