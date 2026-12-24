---
name: temenos-board-convened-integrated-plan
type: decision
tags: [temenos, board, governance, capital-ladder, risk, kelly, remediation]
relevance: [ceo-temenos, cfo-web3, company-secretary, ceo_genesis_holdings]
strength: 9
date: 2026-07-18
source-session: b8622c73
workspace: temenos
status: resolved
related: [[companies-need-real-owning-structure]], [[temenos-live-trading-status]], [[project_temenos_live_failure_rootcause]], [[delegated-authority-matrix-live]]
---

# Temenos Board convened — Integrated Board Plan + capital ladder (18/07/2026)

## What happened
Following the discovery that the live strategy (`momentum_parasite`) lost every trade — see
[[project_temenos_live_failure_rootcause]] — the Guardian rejected a purely-technical fix
("go and sit in the corner... show me the board can function as a board... a long-only strategy was
let into a bear market, sorry but that's a failure"). Three board avatars were convened with
distinct, non-overlapping mandates: **CEO (Temenos)** — company direction and the accountability
chain for strategy quality/deployment; **CFO/Risk** — the capital and risk law; **Company
Secretary** — the board operating model itself.

## The capital ladder (CFO/Risk deliverable)
The structural fix that matters most: **capital is gated upstream of the strategy's own code** — a
staged ladder, each tier earned only on realised *live* out-of-sample performance:

| Tier | Capital |
|---|---|
| Shadow | $0 |
| 1 | $250 |
| 2 | $1,000 |
| 3 | $5,000 |
| 4 | $25,000 |

Under this regime the strategy that blew up could only ever have held $250 — worst possible loss
capped at $250, not the ~82% of a live-but-tiny account that actually occurred (see
[[project_temenos_live_failure_rootcause]] for the $1.52→$0.28 finding).

## The convergence (Company Secretary's key finding)
All three board members, working independently, arrived at the **same** accountability split — the
agent that judged a strategy "good," sized it, and deployed it are now three different accountable
roles (research → validation → deploy → live-risk → infra-safety, one accountable name per
activity). The Guardian's own read: that independent convergence is itself the evidence the board
can function, not just three documents stapled together.

## Deliverable
`genesis_holdings/boards/TEMENOS_INTEGRATED_BOARD_PLAN_2026-07-18.md` — synthesised by the CEO
avatar as chair, integrating all three reports and reconciling the role/decision lists.

## Why this matters
This is the origin of [[companies-need-real-owning-structure]] as a standing principle — the
Guardian's diagnosis here ("who was in charge of this — I dunno, some agent — that's not good
enough") was flagged to propagate to every Genesis company, not just Temenos. It also directly
prefigures the holding-level [[delegated-authority-matrix-live]] (built 21/07), which generalises
this capital-ladder/reversibility logic across the whole portfolio.
