---
name: ceo_temenos_kb
description: Knowledge base index for the Temenos Group CEO avatar
metadata:
  type: reference
  avatar: ceo_temenos
---

# CEO Temenos — Knowledge Base Index

## What to load for each task type

| Task | Load | Notes |
|---|---|---|
| DEGENS product state | `Temenos Platform/degens/CONTEXT.md` | Strategy status, avatar roster, WB-07 blocker |
| Temenos Auction state | `Temenos Platform/temenos/CONTEXT.md` | Auction mechanics, slot rules |
| Prometheus state | `Temenos Platform/prometheus/CONTEXT.md` | Design-only until DEGENS live |
| Brand/UX decisions | `creative_director_brand_ux.md` + `Temenos Platform/production/` | Route to CD avatar |
| Guardian decisions | `Temenos Platform/guardian/CONTEXT.md` | All capital/mainnet approvals |
| Group-level state | `genesis_holdings/groups/temenos/CONTEXT.md` | Open Guardian items |
| Cross-group (TRUSTI) | `genesis_holdings/COMMUNICATION_PROTOCOL.md` | Prometheus × TRUSTI |
| Platform architecture | `Temenos Platform/DOMAIN_SUMMARY.md` | Full product + infra overview |
| Research (ARIA) | `Temenos Platform/aria_research/` | T1-T8 ARIA Bible |
| Performance data | `Temenos Platform/intelligence/briefs/` | Always verify before quoting |

## Key numbers (always verify from source before publishing)

| Metric | Value | Source |
|---|---|---|
| HA Waterfall OOS Profit Factor | 2.561 | `ops/pre_testnet_output/` |
| MP OOS Profit Factor | 3.046 | `ops/pre_testnet_output/` |
| HA Waterfall MaxDD | 7.9% | `docs/strategy_specs/` |
| MP MaxDD | 7.3% | `docs/strategy_specs/` |
| Temenos commission | 27.45% | `contracts/` — PROTECTED |
| Slot count | 100 | `temenos/spec/` — PROTECTED |
| Prometheus Confluence gate | ≥8 | `shared_toolbox/` — DO NOT PUBLISH |
| Tests passing | 619 | `ops/tests/` |

## Current blockers (update each session)

- WB-07: Guardian live_mode approval for HyperLiquid testnet
- PHASE_M: Bull Hauler NST-derived dynamic stop investigation
- ARIA Bible: 11 entries pending Guardian authorisation
- Algo sign-off: ALGO_DEGENS.md + ALGO_TEMENOS.md before live capital

---

## Conversation Graph References

Pre-loaded from `_warehouse/knowledge/conversation_graph/` — verified decisions and context.

| Node | Hook | Load-when |
|------|------|-----------|
| [Temenos ARIA Trading Results](../../../knowledge/conversation_graph/context/temenos-aria-trading-results.md) | PS-013 PF=4.301 WR=70.4% DD=5.4%. SAM+Fib + 4H BMS LIVE. | Every session |
| [Temenos Strategy Generalisation](../../../knowledge/conversation_graph/lessons/temenos-strategy-generalisation-lesson.md) | BMS is BTC-specific. ETH IS/OOS=5-6×. Test second asset first. | Any strategy promotion decision |
| [Prometheus × TRUSTI Integration](../../../knowledge/conversation_graph/context/prometheus-trusti-integration.md) | Highest-revenue opportunity: algo trading + DeFi attestation | Prometheus planning |
| [Gann-Jenkins Research Programme](../../../knowledge/conversation_graph/context/gann-jenkins-research-programme.md) | 8 topics. Central thesis: market = universal harmonic-geometric system. | ARIA research sessions |
| [K-Minimal Method Universal](../../../knowledge/conversation_graph/insights/k-minimal-method-universal.md) | Four-phase method confirmed in 27 discoverers across 5 centuries. | Research strategy |

*ceo_temenos KB | v1.1 | 2026-06-16*

---

<!-- HARVEST-FEED:BEGIN -->

## Harvest Feed (auto-updated 2026-08-11)

Browser-harvested material matching this role's domains — **121 sources**.

- `_warehouse/knowledge/avatar_feeds/ceo_temenos_FEED.md`

<!-- HARVEST-FEED:END -->
