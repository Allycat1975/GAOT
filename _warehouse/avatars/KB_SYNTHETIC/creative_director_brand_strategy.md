---
name: creative_director_brand_strategy_kb_index
description: KB routing index for creative_director_brand_strategy avatar — what to load per engagement type
metadata:
  type: reference
  avatar: creative_director_brand_strategy
  created: 2026-06-19
---

# Creative Director (Brand Strategy) — KB Index

## Shared Creative Department Layer

Load first for all team-aligned creative work:

- `_warehouse/knowledge/creative/CREATIVE_KB_INDEX.md`
- `_warehouse/knowledge/creative/SHARED_PRINCIPLES.md`
- `_warehouse/knowledge/creative/TEAM_ROUTING.md`

Then load this role-specific KB and the project brief.

---

## Quick Routing

| Engagement type | Load these files |
|---|---|
| FOREST rebrand (Phase 0 — discovery) | `forest_brief.md` + `rebrand_process.md` + avatar |
| FOREST rebrand (Phase 1 — visual identity) | `forest_brief.md` + `rebrand_process.md` + `design_principles.md` + avatar |
| Any rebrand project | `rebrand_process.md` + `brand_strategy.md` + avatar |
| Brand strategy / positioning | `brand_strategy.md` + avatar |
| Design review / critique | `design_principles.md` + avatar |
| Typography / colour decisions | `typography_colour.md` (when written) + `design_principles.md` + avatar |
| Web / digital identity | `web_ux.md` (when written) + avatar |
| Category scan | `rebrand_process.md` Stage 4 + avatar |
| Client brief handling | `brand_strategy.md` "Client Brief Handling" section + avatar |

---

## Knowledge Base Directory

```
_warehouse/knowledge/creative_director/
├── KNOWLEDGE_INDEX.md              ← master index
├── urls_all.txt                    ← 33 videos + 4 webpages ingested
├── _media_graph_output/            ← queryable knowledge graph
│   ├── graph.db                    ← SQLite FTS5 — query target
│   ├── graph_nodes.json            ← 1052 nodes
│   ├── graph_edges.json            ← 1905 edges
│   ├── graph_index.md
│   └── graph_visualization.html
└── synthesis/
    ├── rebrand_process.md          ← COMPLETE — Frontier HQ Cura case study + composite methodology
    ├── brand_strategy.md           ← COMPLETE — Double Diamond, Koto, positioning framework
    ├── design_principles.md        ← COMPLETE — P1-P39 across 7 /watch analyses (Satori ×3, Matthew Encina, Frontier HQ ×2, Satori Symbolic Interaction)
    ├── forest_brief.md             ← COMPLETE — FOREST Phase 0 brief + territory hypotheses
    ├── typography_colour.md        ← PENDING — to be written from graph queries
    └── web_ux.md                   ← PENDING — to be written from graph queries
```

---

## Primary Source Videos (Anchor Deep Analysis)

| Video | Source | Status | Principles |
|---|---|---|---|
| K8Z4xHqFg-c | The Frontier / Yugen rebrand | ✅ COMPLETE — 80 frames + transcript | P1–P14 |
| UtEnQCWd0m4 | Satori Graphics — amateur vs pro | ✅ COMPLETE — woven into K8Z | P1–P14 (composite) |
| WFkGbyH24AY | Satori Graphics — designer psychology 2026 | ✅ COMPLETE — 40 frames + transcript | P15–P19 |
| ZvxpaklnMXI | Matthew Encina — Mode rebrand | ✅ COMPLETE — 60 frames + transcript | P20–P25 |
| xwxa_W76I54 | Frontier HQ — Oracle brand world | ✅ COMPLETE — 60 frames + transcript | P26–P29 |
| u3YYcYdIGcI | Frontier HQ — setting creative direction | ✅ COMPLETE — 60 frames + transcript | P30–P36 |
| wBaTNvs8enw | Satori Graphics — Symbolic Interaction | ✅ COMPLETE — transcript only (frames pending faster connection) | P37–P39 |

**7 /watch analyses complete. design_principles.md contains P1–P39.**

---

## Design System Quick Reference

### Colour — FOREST Palette Hypotheses

**Hypothesis A — "Old Growth"**
- Deep Forest Green `#2D4A3E` — anchor, trustworthy
- Bark Brown `#6B4226` — warmth, earth
- Stone Grey `#9E9A93` — neutrality, quiet
- Cream/Bone `#F5F0E8` — background, light
- Amber `#D4850A` — accent, highlight

**APPROVED — "Mycelium Intelligence" (Palette B)**
*Guardian approved 2026-06-19. Dominant register: LIGHT, regenerative, warm-and-clean. NOT dark.*
- Warm Cream `#F2EDE3` — **dominant (~60%)** primary background
- Near Black `#1A2620` — body text (~20%)
- Ochre `#C9962E` — CTA / accent (~10%)
- Charcoal Green `#2A3B2E` — anchor / contrast only (~7% max)
- Muted Rose `#C4937A` — community / human warmth (~3%)
- Sage `#7A9688` — nature / supporting (as needed)
- Pale Sand `#FAF7F2` — card surfaces / nested UI

*Emotional reference: Kinfolk magazine on natural paper. Morning light through canopy. New growth.*

### Typography — FOREST Direction Hypotheses

| Role | Candidate | Note |
|---|---|---|
| Display / heading | Canela / Freight Display / Playfair | Organic serif — editorial trust |
| Body | Geist / Söhne / Aktiv Grotesk | Clean, readable, not tech-cold |
| Accent | TBD | For pull quotes, chapter labels |

**Tone target:** Serious nature magazine (National Geographic editorial) not tech startup.

### Visual Language Candidates

1. **Mycelium networks** (RECOMMENDED) — warm, organic, ownable, maps to platform infrastructure
2. **Tree rings** — circular, mathematical, organic — "proof of growth and permanence"
3. **Seed forms** — potential-heavy, but risk of being generic "growth" brand cliché

---

## Graph Query Reference

```powershell
cd "_warehouse\knowledge\creative_director\_media_graph_output"

# Summary
python ..\..\..\skills\media-knowledge-graph\query.py graph.db --summary

# Topics
python ..\..\..\skills\media-knowledge-graph\query.py graph.db --topics

# Key searches
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "creative direction"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "moodboard territory"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "typography font"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "colour palette"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "logo wordmark"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "brand guidelines"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "client presentation"
python ..\..\..\skills\media-knowledge-graph\query.py graph.db "visual hierarchy layout"
```

---

## FOREST Rebrand Status

| Phase | Status | Notes |
|---|---|---|
| Phase 0: Discovery + Direction | IN PROGRESS | Brief synthesised. Mycelium Intelligence APPROVED. design_principles.md P1-P36 complete. **Next: category scan + build 3 moodboards.** |
| Phase 1: Visual Identity | PENDING | Awaiting Phase 0 Guardian approval |
| Phase 2: System + Application | PENDING | |
| Phase 3: Web + Digital | PENDING | |
| Phase 4: Launch | PENDING | |

**Next action (Phase 0):** Run actual category scan. Build three moodboards. Present to Guardian for territory selection.

---

## IMPLEMENTED DESIGN SYSTEMS

| System | Record | Executable | Status |
|---|---|---|---|
| **FOREST Document Design System** — the printed-page expression of the theforest.digital visual DNA. Parchment `#F3EEE3`, sumi-e ink `#22201B`, single vermilion `#CF4A2C` accent, e-sumi plates mapped to document subject | `_warehouse/knowledge/creative_director/FOREST_DOCUMENT_DESIGN_SYSTEM.md` | `_warehouse/skills/typst-forest-documenter/` | Live 13/08/2026 — 32 docs / 326 pages. Plates pending artwork. Guardian sign-off pending |

**Note for Phase 1:** this is the *document* application only and does not pre-empt the
Stage-6 visual identity. It should be reconciled with Stage 6 when that lands — the
vermilion-discipline rule and the e-sumi plate vocabulary are the parts worth carrying
forward.

---

*KB Version 1.1 — Created 2026-06-19, updated 2026-07-31*  
*Avatar file:* `_warehouse/avatars/creative_director_brand_strategy.md`  
*Built from 33 videos + 4 webpages via media-knowledge-graph + deep /watch synthesis*

---

<!-- HARVEST-FEED:BEGIN -->

## Harvest Feed (auto-updated 2026-08-11)

Browser-harvested material matching this role's domains — **64 sources**.

- `_warehouse/knowledge/avatar_feeds/creative_director_brand_strategy_FEED.md`

<!-- HARVEST-FEED:END -->
