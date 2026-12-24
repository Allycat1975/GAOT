# THE GENESIS HOLDINGS CREATIVE DESIGN PROCESS
## Universal Creative Workflow — Web, Brand, Logo, Campaign, Social
### Version: 1.0 | Date: 2026-06-11
### Maintained by: creative-director skill

---

## PURPOSE

This document is the canonical creative process for the Genesis Holdings Creative Team. It applies to any creative project across any Genesis Holdings brand or IP ACCESS venture — from a single logo to a full website to a campaign. Every team member reads this at the start of a project. Every team member enforces its gates.

The process has 10 phases. Phases 1–4 concern strategy and copy. Phases 5–8 concern design and build. Phases 9–10 concern quality and launch. **Phases 1–4 are sequential gates. You cannot start Phase 5 until Phase 4 is passed.**

---

## THE KNOWLEDGE GRAPH IS ALWAYS PHASE 0

Before every project, every team member reads:
```
C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\KNOWLEDGE-GRAPH.md
```

Open all TREND nodes (strength ≥ 7, not expired). Open all TECHNIQUE nodes relevant to the project type. This is not optional — it is how the team stays current.

---

## PHASE 1: PSYCHOLOGY BRIEF
**Owner:** creative-psychologist
**Inputs:** Project brief from Guardian or client
**Outputs:** Audience psychology profile, emotional arc map, color psychology rationale, trust-stage mapping

**Questions answered in Phase 1:**
- Who is the primary audience archetype? (Garage Innovator / IP Investor / Web3 Native / other)
- What is their core fear? Core desire?
- What identity phrase activates them ("Protect Your Invention" not "Submit Your Idea")?
- What is the emotional arc from hero to footer?
- What color palette rationale serves this audience?
- What trust stage are they in when they arrive? (Awareness / Credibility / Competence / Commitment)

**Gate:** Psychology brief is documented in writing before Phase 2 begins.

---

## PHASE 2: BRAND STRATEGY
**Owner:** brand-strategist
**Inputs:** Psychology brief from Phase 1
**Outputs:** Brand name candidates, tagline, positioning statement, brand voice guidelines

**Only required for new brands or repositioning. Skip to Phase 3 for established brands.**

**What gets decided:**
- Name (3–5 candidates with trademark check flag)
- Tagline (functional, ≤10 words, describes what the product actually does)
- Positioning statement (who it's for, what they get, why believe us, vs alternatives)
- Brand voice (3 adjectives + do/don't examples)
- Game B compliance check (no extractive language)

**Gate:** Guardian approves brand strategy before logo work begins.

---

## PHASE 3: LOGO DESIGN
**Owner:** logo-designer
**Inputs:** Brand strategy from Phase 2, psychology brief from Phase 1
**Outputs:** SVG master, PNGs at 7 sizes, monochrome version, wordmark variants, HTML brand book

**Only required for new brands. Skip for established brands with approved logos.**

**The 4-phase logo workflow:**
1. Brand interview (brief intake, style selection from 55 catalogue, palette from 30 catalogue)
2. Explore 3–5 SVG concepts (present side by side, select ONE direction)
3. Refine iteratively (mark → density → squircle → wordmark proportion → padding → color)
4. Export + brand book generation

**Gate:** Logo passes pre-flight checklist from `techniques/anti-slop-checklist.md`.
Logo is legible at 32px. Guardian approves before Phase 4 begins.

---

## PHASE 4: COPY + TYPEFRAME ← CRITICAL GATE
**Owner:** conversion-copywriter (supported by creative-psychologist)
**Inputs:** Psychology brief, brand strategy, project brief
**Outputs:** Typeframe (copy-only wireframe), power word audit, emotional trigger map per section, full page copy, CTA system, section animation brief

**⛔ PHASE 5 DOES NOT BEGIN UNTIL THIS PHASE IS PASSED ⛔**

**Step sequence:**
1. Product clarity document (4 questions answered in writing)
2. Typeframe hero (headline → subheadline → CTA in plain text)
3. Cold-read test (3 people, 3 questions — passes or rewrites)
4. Power word audit (zero redundant words in H1, H2, CTA)
5. Emotional trigger map (one primary emotion per section, verified for variety)
6. Full page copy (all sections, not placeholders)
7. CTA system (primary / secondary / micro, mapped to commitment gradient)
8. Section animation brief (one line per section for motion-designer)
9. Post-launch strategy document (drafted before design starts, not after launch)

**Gate:** Cold-read test passes. Emotional trigger map is complete and varied.
All copy is written — no "Lorem ipsum" or "content TBD" moves forward.

---

## PHASE 5: UX ARCHITECTURE
**Owner:** ux-psychology skill
**Inputs:** Copy + typeframe from Phase 4, psychology brief from Phase 1
**Outputs:** Information architecture, user flow map, commitment gradient design, progressive disclosure sequence

**What gets decided:**
- Page structure and section sequence (informed by psychology + copy)
- Navigation hierarchy
- Gate points (where wallet / email / full commitment is requested)
- Onboarding flow if applicable
- Accessibility requirements

**Gate:** UX architecture reviewed against `techniques/progressive-disclosure.md`.
Wallet/commitment gate is never before trust has been established.

---

## PHASE 6: VISUAL DESIGN DIRECTION
**Owner:** creative-director (with premium-web-design skill)
**Inputs:** Copy, UX architecture, psychology brief, brand system
**Outputs:** 3-Dial configuration, moodboard/visual references, component selection, design system specification

**Configuration decisions:**
```
THREE-DIAL SETTINGS:
- Design Variance:   [1-10]
- Motion Intensity:  [1-10]
- Visual Density:    [1-10]

VISUAL LANGUAGE:
- Typography: display font + body font (NOT Inter)
- Color system: from brand-strategist or color-psychology-system
- Layout grid: bento / zigzag / asymmetric (NOT 3 equal columns)
- Level target: [Chase AI 1-7]

COMPONENT SELECTION:
- [list components from motion-designer library selected for this build]
```

**References:** Open `inspirations/` nodes matching project type.
Run anti-slop checklist (visual section) before moodboard is approved.

**Gate:** Creative Director approves visual direction. 3-Dial settings locked.

---

## PHASE 7: BUILD
**Owner:** premium-web-design skill
**Inputs:** All previous phases
**Outputs:** Functioning website, responsive at all breakpoints, all copy implemented, no placeholders

**Stack:** Next.js 14+ (App Router), TypeScript, Tailwind CSS, Framer Motion
**Reference:** bio-xyz-clone scaffold at `New IP ACCESS Build\BIO - New IP ACCESS\bio-xyz-clone`

**Build sequence:**
1. Layout scaffold (route structure, header, footer, globals)
2. Typography and color system implementation
3. Hero section (copy-first, then visual)
4. Section-by-section build (follow copy structure from Phase 4)
5. Responsive pass (mobile → tablet → desktop)
6. Static animations (entrance reveals, hover states — Motion Intensity 1-5)
7. WCAG AA contrast check on all text/background combinations

**Gate:** Static build complete, all copy implemented, WCAG AA passes.
No motion work until this gate is passed.

---

## PHASE 8: MOTION
**Owner:** motion-designer
**Inputs:** Static build, animation brief from Phase 4, 3-Dial settings
**Outputs:** Animated build with Framer Motion, GSAP scroll triggers, interactions

**Motion sequence:**
1. Page entrance animations (above fold only, ≤400ms)
2. Scroll-triggered section reveals (viewport-based, `whileInView`)
3. Hover states (cards, CTAs, nav elements)
4. Section illustration animations (each matches the copy-brief from Phase 4)
5. Typography animations (if Motion Intensity ≥ 7)
6. Magnetic CTAs / bendy buttons (if Motion Intensity ≥ 7)
7. prefers-reduced-motion fallbacks for ALL animations

**Gate:** Motion animation brief from Phase 4 is fully implemented.
All animations have reduced-motion fallbacks. No animation exceeds 400ms entrance duration.

---

## PHASE 9: FINAL AUDIT
**Owner:** creative-director
**Inputs:** Complete build from Phases 7+8

Run the full Creative Director Audit from `skills/creative-director/SKILL.md`:
- Copy quality checklist
- Visual quality checklist
- Animation pre-flight
- Logo pre-flight (if applicable)
- Technical quality (WCAG AA, mobile, performance)
- Game B compliance

**Gate:** All checklist items pass. Zero violations.

---

## PHASE 10: LAUNCH + KNOWLEDGE GRAPH UPDATE
**Owner:** creative-director + conversion-copywriter
**Inputs:** Passed Phase 9 audit
**Outputs:** Live project, knowledge graph updates, post-launch strategy activated

**Pre-launch:**
1. Post-launch strategy document is complete and has been shared with Guardian
2. Analytics and heatmap are configured and tested
3. A/B test plan is documented and first test is ready to activate

**At launch:**
- Activate analytics
- Set first A/B test baseline
- Schedule first user interview (within 7 days)

**Knowledge graph update (mandatory):**
- Add any new techniques discovered → `techniques/`
- Add any new tools used → `tools/`
- Add any trend observed during build → `trends/`
- Add project to inspirations if it represents strong work → `inspirations/`
- Update KNOWLEDGE-GRAPH.md index

---

## PROJECT TYPES QUICK REFERENCE

| Type | Required Phases | Skip |
|------|----------------|------|
| New brand (full) | 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 | — |
| Website (established brand) | 1 → 4 → 5 → 6 → 7 → 8 → 9 → 10 | 2, 3 |
| Logo only | 1 → 2 → 3 → 9 → 10 | 4, 5, 6, 7, 8 |
| Landing page | 1 → 4 → 6 → 7 → 8 → 9 → 10 | 2, 3, 5 |
| Campaign (social) | 1 → 4 → 6 → 9 → 10 | 2, 3, 5, 7, 8 |
| Copy only | 1 → 4 → 9 | All others |

---

## CLAUDEKIT MARKETING AGENTS — INTEGRATION POINTS

The Genesis Holdings Creative Team integrates with the claudekit Marketing Agent stack at specific phases:

| Phase | claudekit Agent | Use |
|-------|----------------|-----|
| Phase 1 | `Researcher` / `Scout External` | Competitive landscape for audience research |
| Phase 2 | `Brainstormer` | Brand name ideation when stuck |
| Phase 4 | `Copywriter` | Additional copy options alongside conversion-copywriter |
| Phase 4 | `Funnel Architect` | Conversion architecture review |
| Phase 6 | `AI Artist` | Structured prompts for visual asset generation |
| Phase 9 | `Content Reviewer` | Brand voice consistency QC |
| Phase 10 | `Analytics Analyst` | Post-launch performance analysis |
| Phase 10 | `Campaign Manager` | Multi-channel launch coordination |

---

*Process Version 1.0 — Last updated: 2026-06-11*
*Update this document whenever a phase gate proves insufficient or a new best practice is discovered.*
