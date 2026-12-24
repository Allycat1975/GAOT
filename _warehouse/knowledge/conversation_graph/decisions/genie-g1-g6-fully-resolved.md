---
name: genie-g1-g6-fully-resolved
type: decision
tags: [genie, telco, decisions, pricing, hosting]
relevance: [ceo_genesis_holdings]
strength: 9
date: 2026-06-24
source-session: a1330e5c-7b2b-4a41-bcd7-8b8f7d1d408f
workspace: genesis_holdings
status: resolved
related: [[genesis-innovation-brief-telco-bundle]]
---

# GENIE G-1 through G-6 — All Resolved (supersedes "G-3/G-4 pending")

## Correction this node makes
The existing `genie-build-approved.md` node (2026-06-23) and the 2026-07-03 baseline group-state audit both stated G-3 and G-4 were still pending. A later same-day session (2026-06-24, after the 6-23 board meeting) resolved both. This node is the current state; treat G-3/G-4 "pending" as stale.

## Final decisions
- **G-1:** In-house build (not outsourced)
- **G-2:** BSP for WhatsApp — Twilio or 360dialog
- **G-3:** Hosting — GCP Johannesburg region
- **G-4:** Pricing — **direct/SMME tier confirmed at R499 / R1,499 / R3,499/month.** Correction to initial framing: telco/bank channel is a **separate wholesale model** (per-subscriber, per-query, pilot fee), not the same R499-3499 direct pricing extended to enterprise.
- **G-5:** ARIA study complete — see `boards/G5_ARIA_STUDY_2026-06-21.md`
- **G-6:** Pending Guardian update on outcome (only unresolved item as of this session)

## Still true / unchanged from baseline audit
GENIE remains **local-only, nothing deployed** as of this decision session — resolving G-1 through G-5 is a planning/pricing milestone, not a build milestone. The scaffold (Dockerfile, models, requirements from 2026-06-20) had not moved as of the 2026-07-03 audit.

**How to apply:** when reporting GENIE status, cite G-1/G-2/G-3/G-4/G-5 as resolved and G-6 as the only open decision gate — do not repeat the "G-3/G-4 pending" framing from the 6-23 snapshot.
