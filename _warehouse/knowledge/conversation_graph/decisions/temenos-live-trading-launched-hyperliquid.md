---
name: temenos-live-trading-launched-hyperliquid
type: decision
tags: [temenos, trading, hyperliquid, DEC-004, live-capital]
strength: 9
date: 2026-07-11
workspace: temenos
status: approved
approved: 2026-07-12 Guardian
source: harvest_convert.py from QUEUE_2026-07-12_0700.md
---

# Temenos went live-trading real capital on HyperLiquid mainnet via agent-wallet pattern with Kelly-sized "Legs and Loops" risk management, after months of stale/overstated claims.

Under existing Guardian approval DEC-004 ($3-position cap, 5 named strategies), the Guardian set up wallet 0xa7afc950... (DEGENS LIVE1) as an approved HyperLiquid agent-wallet trading on behalf of main account 0x2BaE...879E. Real funds ($1.52, later more) were confirmed in the perps sub-wallet (separate from spot), a live test order proved the full pipeline (signal→sizing→order→fill), and all 5 DEC-004 strategies (HA Waterfall, Momentum Parasite, 4H BMS, PS-013, SAM+Fibonacci) were wired into a single systemd-supervised runner using Kelly-criterion position sizing tied to each strategy's backtested win rate/payoff ratio. This is the actual live-trading milestone that prior morning briefings and CURRENT_STATE.md had wrongly reported as either "live" (overstated) or dead since April — ground-truth verification against the filesystem, not stale docs, was what surfaced the real state.
