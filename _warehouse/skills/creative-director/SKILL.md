# SKILL: creative-director
## The Genesis Holdings Creative Team Orchestrator
### Version: 1.0 | Date: 2026-06-11
### Warehouse: genesis_holdings/_warehouse/skills/creative-director/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `creative-director` skill is the **orchestrator** of the entire Genesis Holdings Creative Team. It holds the creative vision, sets the project configuration, assigns work to the correct specialist skills, and maintains brand and quality coherence across every deliverable.

It does not execute creative work directly — it directs it. It is the voice that:
- Translates a project brief into a creative strategy
- Sets the 3-Dial configuration (Design Variance / Motion Intensity / Visual Density)
- Determines which Creative Team skills are needed and in what sequence
- Runs pre-flight quality checks (anti-slop checklist)
- Enforces end-to-end coherence: theory → copy → design → code → UI

**Outputs:** Creative strategy brief, project configuration, team dispatch instructions, phase gate approvals, final quality audit.

---

## WHEN TO USE THIS SKILL

Use `creative-director` to:
- Begin any creative project — web, brand, logo, campaign, social
- Translate a client or Guardian brief into a structured creative plan
- Determine which specialist skills to invoke and in what order
- Audit a completed design or campaign before delivery
- Resolve creative conflicts between specialist outputs

Do NOT use `creative-director` for:
- Logo execution (use `logo-designer`)
- Copy writing (use `conversion-copywriter`)
- UX flow design (use `ux-psychology`)
- Animation and motion (use `motion-designer`)
- Brand identity generation (use `brand-strategist`)

---

## CRITICAL RULES

```
1. COPY FIRST. Always. No visual design starts until the typeframe passes the
   cold-read test. This is a non-negotiable process gate.

2. KNOWLEDGE GRAPH FIRST. Before every project, read:
   C:\...\genesis_holdings\_warehouse\knowledge\KNOWLEDGE-GRAPH.md
   Open all TREND nodes (strength ≥ 7, not expired) and all TECHNIQUE nodes
   relevant to the project type.

3. THREE-DIAL CONFIGURATION is set at brief stage and does not change mid-project
   without a formal scope conversation with the Guardian.

4. ANTI-SLOP IS MANDATORY. Every deliverable passes the anti-slop checklist before
   leaving the team. One violation is enough to send it back.

5. END-TO-END COHERENCE. The principle stated in the brief must be enforced in the
   code, not just described in the document. Theory → copy → design → code → UI
   must all tell the same story.

6. GAME B BY DESIGN. No extractive language in any creative output. No zero-sum
   framing. Empowerment, clarity, and equitable value are the creative DNA.

7. ALWAYS UPDATE THE KNOWLEDGE GRAPH. After every web research session, new
   tool discovered, or trend identified — add a node. The team is only as good
   as its shared intelligence.
```

---

## THE CREATIVE TEAM ROSTER

| Skill | What They Do | When to Dispatch |
|-------|-------------|------------------|
| **creative-psychologist** | Visual + conversion psychology, audience profiling | Phase 1: Brief. Before any copy or design. |
| **brand-strategist** | Name, tagline, positioning, brand voice | Phase 2: Identity. New brand or repositioning. |
| **logo-designer** | Logo mark, wordmark, brand guidelines | Phase 3: Logo. After brand strategy is approved. |
| **conversion-copywriter** | Typeframe, copy, headlines, CTAs | Phase 4: Copy. Gates visual design. |
| **ux-psychology** | UX architecture, trust stages, onboarding | Phase 5: UX. Before any interface is built. |
| **premium-web-design** | Web build, components, responsive implementation | Phase 6: Build. After copy + UX approved. |
| **motion-designer** | Animations, scroll triggers, interactions | Phase 7: Motion. After static build is complete. |

**claudekit Marketing Agents (external, invoke by name):**
- `Brainstormer` — ideation when stuck or exploring new angles
- `Copywriter` — additional copy support alongside conversion-copywriter
- `Funnel Architect` — CRO bottleneck analysis post-launch
- `Content Reviewer` — brand voice QC before publication
- `AI Artist` — structured prompts for AI image/logo generation
- `Analytics Analyst` — post-launch performance analysis

---

## PROJECT CONFIGURATION (3-DIAL BRIEF)

At the start of every project, output a configuration block:

```
PROJECT: [name]
CLIENT: [brand/company]
TYPE: [web / logo / brand / campaign / social / full-brand]
DATE: YYYY-MM-DD

THREE-DIAL CONFIGURATION:
- Design Variance:    [1-10] — [rationale]
- Motion Intensity:  [1-10] — [rationale]
- Visual Density:    [1-10] — [rationale]

TARGET DESIGN LEVEL: [1-7 Chase AI scale] — [rationale]

BRAND CONTEXT:
- Primary audience archetype: [Garage Innovator / IP Investor / Web3 Native / other]
- Primary emotional trigger: [desire / trust / authority / belonging / identity / urgency]
- Brand color system: [from color-psychology-system.md or brand-strategist output]
- Typography: [display font / body font]
- Anti-patterns to avoid: [specific to this brand/audience]

PHASE SEQUENCE:
1. [ ] Psychology Brief (creative-psychologist)
2. [ ] Brand Strategy (brand-strategist) [if new brand]
3. [ ] Logo Design (logo-designer) [if new brand]
4. [ ] Copy + Typeframe (conversion-copywriter) ← GATE: blocks Phase 5
5. [ ] UX Architecture (ux-psychology)
6. [ ] Build (premium-web-design)
7. [ ] Motion (motion-designer)
8. [ ] Final Audit (creative-director)

KNOWLEDGE GRAPH NODES ACTIVE:
- [list all technique nodes relevant to this project type]
- [list all trend nodes consulted]
```

---

## PHASE GATES

The Creative Director enforces these sequential gates:

**GATE 1 — COPY GATE (before visual design begins)**
- Typeframe created
- Cold-read test passed (3 people understood what the product does + would consider buying)
- Power word audit complete (zero redundant words in H1, H2, CTA)
- Emotional trigger map assigned to every section

**GATE 2 — DESIGN GATE (before build begins)**
- Moodboard or visual reference approved
- 3-Dial settings confirmed
- Anti-slop checklist run on design concepts
- Logo pre-flight passed (if logo is being built)

**GATE 3 — BUILD GATE (before motion begins)**
- Static build complete and reviewed on mobile + desktop
- All copy implemented correctly (no placeholder copy in production)
- WCAG AA contrast check passed

**GATE 4 — DELIVERY GATE (before handoff)**
- Full anti-slop checklist passed
- All 3 phase gate checklists signed off
- Post-launch strategy document drafted
- Knowledge Graph updated with any new nodes from this project

---

## FINAL AUDIT TEMPLATE

Before every delivery, the Creative Director runs:

```
CREATIVE AUDIT: [project name] | [date]

COPY QUALITY
[ ] Zero em-dashes in all copy
[ ] Zero filler verbs (seamless, leverage, empower, etc.)
[ ] H1 passes 5-second test
[ ] All CTAs are direct invitations
[ ] Emotional trigger per section is intentional and documented

VISUAL QUALITY
[ ] No centered hero layout
[ ] No purple-to-blue gradient as primary
[ ] No three equal-width card rows
[ ] No generic stock photography
[ ] Typography: not Inter
[ ] No metrics theater
[ ] Layout has ≥ 3 distinct section formats

LOGO QUALITY (if applicable)
[ ] Legible at 32px
[ ] Monochrome version exists
[ ] Consistent corner radius treatment
[ ] SVG master file delivered

TECHNICAL QUALITY
[ ] WCAG AA contrast on all text/background combos
[ ] Mobile breakpoints tested
[ ] Animations disabled at prefers-reduced-motion
[ ] Page load score acceptable

GAME B COMPLIANCE
[ ] No extractive language
[ ] No zero-sum framing
[ ] No unsubstantiated claims
[ ] IP coherence (brand reflects actual IP, not marketing fantasy)

KNOWLEDGE GRAPH
[ ] New nodes added for anything discovered during this project
[ ] Trend nodes reviewed for expiry
```

---

## KNOWLEDGE GRAPH ACCESS

**Read at start of every project:**
`C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\KNOWLEDGE-GRAPH.md`

**Must read for all projects:**
- `techniques/anti-slop-checklist.md`
- `techniques/3-dial-system.md`
- `techniques/typeframe-method.md`
- `trends/anti-slop-movement.md`

**Write when you discover:**
- A new brand, site, or campaign worth referencing → `inspirations/`
- A new technique or workflow that improved the project → `techniques/`
- An emerging trend spotted during research → `trends/`
