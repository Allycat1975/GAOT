---
name: j2-paperclip-company-structure
type: decision
tags: [paperclip, company-structure, architecture, option-b, groups, brands]
relevance: [ceo_genesis_holdings, ceo_startup_specialist, company_secretary, cfo_portfolio]
strength: 10
date: 2026-05-16
source-session: genesis_holdings-architecture
workspace: genesis_holdings
status: resolved
related: [[j1-genesis-holdings-naming]], [[genesis-system-phase-state]]
---

# J.2 — Paperclip Company Structure: Option B Resolved

## Decision
**Option B: Brand = Paperclip Company.**

Each brand (Partii, TRUSTI, ROOT-IV, Civium, Pump.Project, Bespoke Nutrition, Archimedes, Yes Pleez) is its own independent Paperclip Company. The IP ACCESS platform itself = "ip_access_platform" Paperclip Company. LEX = "lex" Paperclip Company.

**Groups (IP ACCESS, Temenos) are NOT Paperclip entities.** They are conceptual containers tracked via tag/label in Beads only (e.g. tag `"ip_access"` on all IP ACCESS Beads).

## Options Considered
- **Option A:** Group = Paperclip Company, brands = Projects within it. Rejected: creates a hierarchy that forces brand work to route through a group-level gate, adding latency.
- **Option B (chosen):** Brand = independent Paperclip Company. Groups are labels only.

## Rationale
Brand autonomy. Each brand operates independently within its domain. No inter-brand dependency at the Paperclip routing level. Groups exist for strategic coherence, not operational routing.

## Downstream Impacts
- All GENESIS.md files at Group level describe Groups as "conceptual containers, not Paperclip entities"
- Beads tagging regime: every Bead from a brand carries its group tag (`ip_access`, `temenos`, `agora`)
- Paperclip deployment: one server instance running all brand Companies

## Status
Fully resolved. All 9 brand Companies + IPA + LEX created. Structure operational.
