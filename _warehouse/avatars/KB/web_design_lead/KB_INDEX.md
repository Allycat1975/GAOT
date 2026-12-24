---
avatar: web_design_lead
kb_version: 1.0
created: 2026-07-13
last_updated: 2026-07-13
deployments: 1
nodes_deployed: [FOREST]
update_cycle: Stage 05 self-improvement — reads all Beads tagged `avatar:web_design_lead` across all nodes, extracts learnings, proposes KB entries for Guardian approval (J.7)
---

# Web Design Lead — Knowledge Base Index

Loaded at the start of every `web_design_lead` session alongside the avatar persona.

---

## Shared Creative Department Layer

Load first:

- `_warehouse/knowledge/creative/CREATIVE_KB_INDEX.md`
- `_warehouse/knowledge/creative/SHARED_PRINCIPLES.md`
- `_warehouse/knowledge/creative/WEB_AND_UX_PLAYBOOK.md`
- `_warehouse/knowledge/creative/TEAM_ROUTING.md`

Then load this role-specific KB and the current project brief.

---

## Domain Learnings

### Marketing system automation overlap (2026-08-12)
- Load `_warehouse/skills/marketing-system-automation/SKILL.md` when Design is asked to support ad
  template factories, generated creative variants, campaign dashboards, or landing pages tied to
  marketing automation.
- For dashboards, assemble and understand the data model before skinning the UI. Design starts after
  `marketing_analytics_ops` has named sources, joins, metrics, and alert states.
- For ad/static/video variants, Design owns template integrity, brand consistency, visual hierarchy,
  and `creative-quality-gate`; Marketing owns bottleneck, channel, audience, offer, and performance
  readout.

### FOREST (2026-07-04 → 2026-07-07, pre-avatar — folded in retroactively)
- **The two-register principle**, Guardian-confirmed: warm/emotional owned assets (the FOREST film,
  Pixar cast) lead engagement surfaces (hero); systematic/generative marks (the mycelium/organism
  system) serve communicative surfaces (how-it-works, logo, data displays). Reversing this reads as
  "cool but sterile" for a hero. See `standard-excellent` project memory.
- **Flat over boxy:** a bordered/boxed join-form reads as a gate and is intimidating even when
  functionally fine. A single flat pill CTA that progressively reveals one input field converts better
  and reads as premium. Corrected on direct Guardian feedback ("flatten this out... too square is
  intimidating").
- **Cinematic hero recipe that landed as "STANDARD EXCELLENT":** full-bleed film on load → resolves
  into the page (headline + flat CTA fade up) → vignette + directional scrim + subtle film grain for
  cinematic grade → sound toggle, not forced audio. Full spec: project memory `standard-excellent.md`.

## Active Failure Patterns

- **Silent script-halt from a bad element lookup:** `getElementById('heroscroll')` on a section whose
  actual id was `top` returned null; the very next line (`sec.offsetTop`) threw, which silently killed
  the entire script — every frame/copy block stayed at its CSS-default `opacity:0`. Result: a completely
  blank hero with no console-visible symptom from reading the source. **Fix pattern:** prefer resilient
  selectors (class-based) over id-based when the id isn't guaranteed stable across edits; add a CSS
  fallback so frame 0 / first state is visible by default regardless of script success.
- **`overflow-x: hidden` silently breaks `position: sticky`:** applying it to any scroll-ancestor of a
  sticky element turns that ancestor into a scroll container, disabling sticky behaviour with zero error
  output. **Fix pattern:** use `overflow-x: clip` instead when horizontal overflow containment is needed
  on a page using sticky/pinned sections.
- **Both of the above were reported as "fixed" from reading the diff, not from rendering** — the direct
  origin of the standing verify-by-render rule (see `feedback-verify-before-notify` project memory). Never
  repeat: render headless, screenshot every state, look, before reporting a UI deliverable as working.

## Decisions Log Summary

> Populated by Stage 05 as `avatar:web_design_lead`-tagged Beads accumulate across deployments.

---

## KB Maintenance Protocol

Same as all avatars: Stage 05 self-improvement reads all `avatar:web_design_lead` Beads across nodes,
proposes KB entries, Guardian approval (J.7) before this file is updated outside a session.

---

*web_design_lead KB_INDEX.md | v1.1 | Genesis Holdings Warehouse | 2026-07-13, updated 2026-07-31*
*Companion to: `_warehouse/avatars/web_design_lead.md`*

---

<!-- HARVEST-FEED:BEGIN -->

## Harvest Feed (auto-updated 2026-08-11)

Browser-harvested material matching this role's domains — **64 sources**.

- `_warehouse/knowledge/avatar_feeds/web_design_lead_FEED.md`

<!-- HARVEST-FEED:END -->
