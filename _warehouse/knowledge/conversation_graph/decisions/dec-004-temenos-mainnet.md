---
name: dec-004-temenos-mainnet
type: decision
tags: [temenos, degens, ha-waterfall, momentum-parasite, mainnet, live-trading, dec-004, wb-07]
relevance: [ceo_genesis_holdings, ceo_startup_specialist]
strength: 10
date: 2026-06-21
workspace: temenos
status: resolved
related: [[temenos-aria-trading-results]]
---

# DECISION: DEC-004 — HA Waterfall + Momentum Parasite LIVE on Mainnet

## Decision Approved: 2026-06-21

DEC-004 approved the live mainnet deployment of:
- **HA Waterfall r4d** (High Alpha Waterfall, revision 4d)
- **Momentum Parasite r4d** (revision 4d)

Both confirmed live with a **$3 smoke test** on mainnet.

## Full Temenos Platform Status at DEC-004

| Component | Status |
|---|---|
| HA Waterfall r4d | ✅ LIVE on mainnet |
| Momentum Parasite r4d | ✅ LIVE on mainnet |
| DEGENS Frontend | ✅ Built (needs backend wiring) |
| Temenos Frontend | ✅ Built (needs backend wiring) |
| Prometheus Agent System | ✅ Built — 58,000+ lines |
| Backend API (FastAPI) | ✅ Built |
| Test suite | ✅ 221/221 passing |

## Active Gate: WB-07 — CONFIRMED STILL OPEN (verified 2026-07-03)
Deploy to GCP VM and confirm first live signal fires correctly.
- Infrastructure approved: Google Cloud VM
- Wallet: `0x2b6e01650dc4c0548e477f970c9a6b20d23b078c` ("DEGENS LIVE")
- The DEC-004 approval doc (`Temenos Platform\guardian\approvals\2026-06-21-approval-live-validation-3usd-mainnet.md`) names the designated log destination as `intelligence/journal/` and its own "Next Gate" step 1 is "Review trade log in intelligence/journal/." **That folder is empty** (verified 2026-07-03, 12 days after approval) — no live signal has fired and been logged. This corrects an earlier, less precise check that looked at `ops/logs/testnet_trade_log.jsonl` (a different, unrelated paper-trading log) and concluded the same thing by a weaker path. WB-07 should be treated as genuinely unresolved, not just unconfirmed — the designated evidence location exists and is empty.

## Guardian V8 Issue
Guardian V8 is underwater (PF=1.045, MaxDD=147.9%). Phase M investigation underway: NST-derived dynamic stop lookback being evaluated.

## ARIA Research Stream (Stream A)
- T1-T8: All 8 papers CERTIFIED (mean fitness 2.84/3.0)
- 11 Bible entries pending Guardian authorisation: T4-A/B, T5-A/B/C, T6-A/B/C, T7-A/B/C
- 5 open T8 predictions need re-run after squaring implementation

## Critical Note
The June 21 Temenos session (DEC-004) was NOT harvested before June 23 session close. This caused the v1 Situation Snapshot to incorrectly state "DEGENS: Build not started." This was one of the most significant knowledge graph gaps discovered on 2026-06-23.
