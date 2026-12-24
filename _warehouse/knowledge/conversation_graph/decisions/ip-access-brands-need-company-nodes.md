---
name: ip-access-brands-need-company-nodes
type: decision
tags: [ip-access, governance, jvc, paperclip, structure]
relevance: [ceo_genesis_holdings]
strength: 8
date: 2026-06-29
source-session: f3218b17
workspace: ip_access
status: open
related: []
---

# Guardian Decision: Every IP-ACCESS-Build Brand Needs a Matching Company Node

## The instruction
Guardian, 2026-06-29, in the IP ACCESS build workspace: "each of these brands `C:\Users\Laurien\Downloads\IP ACCESS build\Pheromind-IP ACCESS 1-6-2025\Pheromind-main\brands` must have its own company `C:\Users\Laurien\Downloads\genesis_holdings\groups\ip_access` — this should have the same capacities as a JvC Paperclip company `C:\Users\Laurien\Downloads\JVC Paperclip Company`. Let's give each project the tools to achieve its goals."

## Why this matters — it's still not done
The 2026-07-03 baseline group-state audit independently found the exact gap this decision was meant to close: `groups/ip_access/companies/` contains undocumented folders (two "agora" variants, be-free, karoo-customs, xairu-equine) with no entry in the group's brand table, and the real production work (theofrest.digital rebrand, IP ACCESS platform build) lives entirely in the separate `IP ACCESS build\Pheromind-IP ACCESS 1-6-2025` workspace, disconnected from `groups/ip_access`. This decision, if actioned, would fix that structural disconnect — as of the 07-03 audit it had not been.

## Status
**Partially actioned 2026-07-03.** All 8 brand folders (`archimedes, bespoke-nutrition, civium, partii, pump-project, root-iv, trusti, yes-pleez`) already existed 1:1 as company nodes under `groups/ip_access/companies/` — the gap was capacities, not folders. Added `_beads/` (company-level activity log) and `matters/CONTEXT.md` (matter-lifecycle tracking, pointing to `ip/README.md` as the IP-content source of truth) to all 8, matching JvC Paperclip Company's structure. **Not yet done:** actually opening real matter files when attorney review starts, and reconciling the 5 undocumented extra folders (`agora-*` x2, `be-free`, `karoo-customs`, `xairu-equine`) into the group's brand table — those remain open.

**How to apply:** when Partii/ROOT-IV/Archimedes attorney review actually begins, open a matter in both the brand's own `matters/` folder AND confirm a matching LEXA-### file exists in the LEX workspace — this was the exact discrepancy this whole audit trail surfaced (board minutes said "briefed to LEX," no file existed anywhere).
