# BRAND IDENTITY & GO-TO-MARKET PLAYBOOK
## The reusable, capability-wired process. Run: SOUK → GENIE → Temenos (improve it each pass).
## v1.0 | 2026-07-12 | Assembles existing Genesis skills + the 33-video design corpus + Claude marketplace skills.

> **Origin (Guardian directive, 2026-07-12):** the ad-hoc distribution content for SOUK was flat
> and wouldn't pull traffic. Rather than reinvent, we audited what already exists — and found a
> full toolkit. This playbook wires those capabilities into one sequenced process, improved from
> the Creative Director avatar's methodology, and applies it product-by-product, refining as we go.

---

## THE CORE PRINCIPLE (from the `conversion-copywriter` skill — this reorders everything)

**Copy is the product. Design amplifies good copy; it cannot create it.** No visual work begins
until the copy passes a "typeframe test" (a copy-only wireframe that stands on its own). This is
the discipline that was missing — it's why flat feature-list copy slipped through. Every phase
below respects this: substance and words come before pixels.

---

## THE CAPABILITY MAP (what we already have — use it, don't rebuild it)

### Warehouse skills (`_warehouse/skills/`)
| Skill | Role in this playbook |
|---|---|
| **conversion-copywriter** | Phase 2 — the copy/positioning engine. Typeframe, power-word audit, emotional-trigger map, CTA system. Gates all visual work. |
| **brand-strategist** | Phase 3 — generates the identity package (name candidates, logo directions, palette, type, tagline, positioning, voice), grounded in the venture's IP. |
| **creative-director** | Phase 3 — art direction, the 3-territory design board, coherence across the system. |
| **creative-psychologist** / **ux-psychology** | Phases 2-4 — why the copy/design *works* on the target mind (agent-builder or end user). |
| **logo-designer** / **motion-designer** | Phase 3 — the mark + motion principle. |
| **premium-web-design** / **signature-web** | Phase 4 — the actual site build, at a premium bar. |
| **creative-quality-gate** | Every phase exit — the standard-excellent gate; nothing ships flat. |
| **conversation-harvester** / **media-knowledge-graph** | Ingest more reference (videos, competitors) into queryable knowledge when needed. |

### Video-derived design knowledge (`_warehouse/knowledge/creative_director/`)
- **33 videos + 4 webpages** → queryable graph (`_media_graph_output/graph.db`, 1052 nodes, SQLite FTS5).
- **`synthesis/design_principles.md`** — P1–P39 across 7 video analyses (Satori Graphics ×3, Matthew Encina, Frontier HQ ×2). Load in Phase 3.
- **`synthesis/brand_strategy.md`** — Double Diamond, Koto positioning framework.
- **`synthesis/rebrand_process.md`** — the composite methodology (Frontier HQ Cura case study).
- ⚠️ **PENDING (write from graph queries — directly needed now):** `typography_colour.md`, `web_ux.md`. These were scoped but never written; complete them as part of the SOUK pass since we need them for the site.

### Claude marketplace skills (available in-session)
| Skill | Role |
|---|---|
| **artifact-design** | Phase 3-4 — build the Design-Direction Board and page mockups as shareable Artifacts (load it before designing any page). |
| **humanize** | Phase 2 — strip the "AI-generic" register from copy so it reads human/authored. |
| **dataviz** | Phase 4 — any chart/metric/comparison on the site, built to one system. |
| **watch** | Phase 1 — analyze any NEW reference videos the Guardian supplies, feed into the graph. |

---

## THE PROCESS (7 phases, sequenced; each has a skill + a quality gate)

### Phase 0 — Brief Expansion & Two-Audience Split *(improvement over the base process)*
- Expand the brief (don't take it at face value — Creative Director principle #1).
- **NEW: split the audience.** Agent-native products (SOUK, later others) sell to *bots AND the
  humans who deploy them*. Design BOTH surfaces with equal rigor: the human landing page AND the
  agent-facing surface (agent card, MCP tool descriptions, Hello World — how an agent "reads" the
  brand). One is not a footnote to the other.
- Output: expanded brief + the two audience definitions.

### Phase 1 — Category Scan & Reference *(Creative Director "Category Before Canvas")*
- Study the category's conventions (what do agent-marketplaces / DeFi / dev-tools look and sound
  like?) so we decide deliberately whether to conform or break.
- Use **watch** on any new Guardian-supplied reference; query the existing video graph.
- Output: category conventions + the deliberate stance (conform where it builds trust, break where it wins attention).

### Phase 2 — Offerings-as-Product + Copy/Positioning *(the substance — do this BEFORE visuals)*
- **NEW: Offerings-as-Product.** On a marketplace, the offerings ARE the brand. Define what
  actually trades and HOW, grounded in the real asset model (`agora/market/asset_registry.py`) —
  every asset class, its trade mechanics, its unit, its trust anchor. An empty/vague market is a
  dead brand regardless of visuals.
- **Copy/positioning** via **conversion-copywriter**: the provocative traffic hook, the typeframe,
  the CTA system. Run **humanize** on it. This must pass the typeframe test before Phase 3.
- Gate: `creative-quality-gate` + the typeframe test.
- Output: offerings catalogue + the positioning/hook + copy-only wireframe.

### Phase 3 — Brand Identity System *(Creative Director + brand-strategist + design_principles)*
- **brand-strategist** → identity package. **creative-director** → the 3-territory Design-Direction
  Board (never one). Load `design_principles.md` (P1–P39) + write the pending `typography_colour.md`.
- **logo-designer** (mark before wordmark), **motion-designer** (a motion principle if digital).
- Build the board as an **artifact-design** Artifact.
- Gate: `creative-quality-gate` (standard-excellent). Guardian picks the territory.
- Output: chosen visual identity system (palette-as-system, type, mark, motion, section map).

### Phase 4 — Build the Surfaces *(premium-web-design / signature-web + the agent surface)*
- Human site: **premium-web-design** / **signature-web** on top of the passed copy + chosen identity.
- Agent surface: the agent card, MCP tool descriptions, and Hello World rewritten to the same
  brand + copy standard (Phase 0's second audience).
- **dataviz** for any metrics; **humanize** final pass.
- Gate: `creative-quality-gate` + verify-before-reporting (render and look, don't trust "done").

### Phase 5 — Distribution Content *(rebuild the flat content on top of 1-4)*
- Rewrite every distribution asset (directory listings, Show HN, Reddit, the GitHub PR) on the
  positioning from Phase 2 — so they pull traffic. This is where the original flat content gets replaced.

### Phase 6 — Capture & Improve *(the meta-loop)*
- After each product pass, log what worked/failed to the conversation graph (harvest) and update
  THIS playbook. SOUK is pass 1; GENIE and Temenos refine it.

---

## RUN ORDER
1. **SOUK** (now) — agent-native, so Phase 0's two-audience split is front-and-centre; offerings are the substance.
2. **GENIE** — human-facing SaaS; the "MY GENIE" single-bot identity.
3. **Temenos / DEGENS** — the "best algos in the world" positioning; the doubled-in-X-days proof as the hook.

Each pass: run the phases, then improve this doc (Phase 6).

---
*brand_identity_playbook.md | Genesis Holdings Warehouse Process | v1.0 2026-07-12*
*Assembles: conversion-copywriter, brand-strategist, creative-director, creative-quality-gate, logo/motion-designer, premium-web-design/signature-web, ux-psychology + the 33-video design corpus (design_principles.md P1-P39) + Claude marketplace skills (artifact-design, humanize, dataviz, watch).*
