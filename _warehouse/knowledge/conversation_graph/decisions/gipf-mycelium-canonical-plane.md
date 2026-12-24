---
name: gipf-mycelium-canonical-plane
type: decision
tags: [gipf, mycelium, architecture, canonical, projection, myci]
relevance: [ceo_genesis_holdings, ceo_myci, ceo_platform_web3]
strength: 9
date: 2026-11-02
source: Guardian ruling 2026-11-02 — "Mycelium is the canonical source of truth"
workspace: GIPF
status: active
related: [[gipf-lifecycle-control-plane]], [[gipf-modularity-mount-manifest]]
---

# Ruling — Mycelium is canonical; GIPF's store is a projection

Guardian, 2026-11-02: item 5 of the forward plan, pulled forward. **Mycelium is the canonical
source of truth.** This supersedes D-004's implication that GIPF's file store is canonical.

## What changes

| Before | After |
|---|---|
| GIPF store = canonical, labelled `gipf-canonical` | GIPF store = **projection**, rebuildable, labelled `local-projection` / `unverified` |
| Writes commit locally | Writes are gated on canonical reachability; strict mode refuses the write and returns 503 `canonical_unreachable` |
| Gates read the local store as truth | Gates read a projection; a stale projection may be displayed but must not authorise action (spec §8.4, already enforced by `context.resolve`) |
| No receipt for a mutation | Every mutation records `canonical_wire`, `canonical_status`, `canonical_receipt` on its evidence |

Two modes, both explicit: `GIPF_CANONICAL=mycelium` (strict — no canonical, no write) and
`local-dev` (projection only, every response labelled unverified). There is no third, silent mode.

## Which files are the real ones

The machine holds three GAOT trees and they are not interchangeable. Established from git and
file sizes, not memory:

- `Downloads/GAOT` — genesis/main @ 2026-09-19. **Stale**; its `packages/mycelium-contracts` is a
  one-line stub and has no `ports.ts`. Never a source of truth.
- `genesis_holdings/GAOT` — genesis/p0-contract-baseline @ 2026-10-27 "demote the GAOT console to
  presentation: remove donor authority". **This is the console**, read-only, `doc/genesis` present.
- `genesis_holdings/_warehouse/tools/gaot1` — its own repo @ 2026-10-27. **This is the kernel** that
  actually executed `RUN-20261102-203018` and returned `ok: true`.
- `MYCI Company` — **canonical Mycelium**: 681-line contracts (`ports.ts`, `index.ts`),
  `apps/mycelium-api` serving `POST /v1/commands/<wire>` and `GET /v1/health`.

The console rig now resolves its path from `mount.json`, so the manifest is the only place a tree is
named and a stale default cannot silently win.

## State at ruling

Mycelium is **not running** on this host (nothing on 54329 or an API port; it needs Postgres and
Supabase auth). So the honest configuration today is `local-dev`: GIPF works, and every record it
produces says it is a projection awaiting canonical confirmation. Wiring it to a live Mycelium is a
configuration change (`MYCELIUM_API_URL`), not a code change.
