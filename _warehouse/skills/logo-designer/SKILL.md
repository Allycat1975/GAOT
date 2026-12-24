# SKILL: logo-designer
## Iterative Logo + Brand Mark Creation
### Version: 1.0 | Date: 2026-06-11
### Warehouse: genesis_holdings/_warehouse/skills/logo-designer/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `logo-designer` skill creates complete brand mark systems through a structured, iterative art direction process. It combines three approaches into one workflow: the neonwatty 4-phase SVG generation process, the claudekit 55-style + 30-palette framework, and the art direction principles from the Granular brand case study. The result is a logo that feels like it came from a premium brand studio — because it was directed like one.

**Outputs:** SVG master file, PNG exports at 7 sizes (16/32/48/192/512/1024/2048px), monochrome version, reversed version, wordmark variants, and optionally a one-shot HTML brand book.

---

## WHEN TO USE THIS SKILL

Use `logo-designer` when:
- A new brand requires a mark and wordmark from scratch
- An existing brand needs a refresh or new variant
- A product or sub-brand needs a secondary mark
- A brand guidelines document is needed

Do NOT use `logo-designer` when:
- Only a colour palette or typography system is needed (use `brand-strategist`)
- The task is a full website or marketing design (use `premium-web-design`)
- The brand name hasn't been confirmed (complete `brand-strategist` first)

---

## CRITICAL RULES

```
1. NEVER accept Phase 2 output as final. The first generation is a starting point.
   Art direction through conversation is the process. One-shot logo design is not.

2. MARK BEFORE WORDMARK. Focus on getting the icon/mark correct first. Only
   introduce the wordmark in Phase 3 after the mark direction is approved.

3. DENSITY IS ALWAYS TOO HIGH on first iteration. The first art direction note
   is almost always to reduce complexity. Expect it. State it early.

4. SPECIFICITY WINS. "Two blocks per row and column" works.
   "Simpler" does not. Give Claude exact design instructions.

5. SQUIRCLE TREATMENT is applied in refinement, not generation. Approve the
   mark shape first, then apply squircle radius.

6. EXPORT VERIFICATION. Before delivery, the 32px favicon must be legible to
   a human eye. If it isn't, continue refining.

7. PRE-FLIGHT MANDATORY. Run logo pre-flight from anti-slop-checklist.md
   before every delivery.
```

---

## THE 4-PHASE WORKFLOW

### PHASE 1 — BRAND INTERVIEW
Before any generation, gather:

```
LOGO BRIEF INTAKE:

Brand Name: [name]
Brand Meaning: [what the name means and why it was chosen]
Core Mechanism: [what the product actually does — technical truth, not marketing]
Target Audience: [who uses this, in concrete human terms]
Brand Personality (3 adjectives): [e.g., "precise, warm, unconventional"]
Visual References (3 logos admired): [describe each and WHY it works for them]
Style Preferences: [from 55-style catalogue — ask client to select 1-3]
Color Preferences: [from 30-palette catalogue — ask or recommend from color-psychology-system]
Hard Constraints: [anything that must not appear — shapes, associations, colours]
Platforms: [where the logo will live — web, app, merchandise, signage]
```

**55 Logo Style Categories (from claudekit logo-design):**
- Geometric: Minimal, Bauhaus, Swiss, Constructivist
- Lettermarks: Monogram, Typography-first, Slab
- Symbols: Abstract, Pictorial, Emblem
- Wordmarks: Script, Modern, Vintage
- Combination: Icon + Text, Badge, Shield

**30 Palette Categories (from claudekit logo-design):**
- Tech/SaaS: blues, teals, electric accents
- Creative/Media: bold primaries
- Finance: navy, gold, forest green
- Wellness: sage, beige, warm white
- Consumer: coral, orange, vibrant accents
- Industrial/Engineering: charcoal, steel blue, orange

### PHASE 2 — EXPLORE (3–5 SVG concepts)
Generate 3–5 **distinct** concepts — not variations on one idea. For each:
- Icon mark only (no wordmark yet)
- Grid anatomy breakdown
- Brief rationale (1 sentence)

Present side-by-side. Ask the client/Creative Director to choose ONE direction.
Do not iterate on multiple concepts simultaneously.

### PHASE 3 — REFINE (iterative conversation)
Apply art direction in this order — ONE note per round:

```
Round 1: Mark shape — is the form correct?
         → "Make the G form from only 8 squircles on a 4×4 grid"
Round 2: Density — almost always too complex
         → "Reduce to two blocks per row and column"
Round 3: Apply squircle treatment to approved shape
Round 4: Add wordmark — check proportion (icon usually too large vs text)
         → "Reduce icon scale by 20% relative to wordmark"
Round 5: Padding balance — consistent internal/external spacing
Round 6: Color application — test on dark AND light backgrounds
Round 7: Final variants — horizontal, stacked, icon-only, monochrome
```

### PHASE 4 — EXPORT
Deliver:
- SVG master (vector, scalable)
- PNG at: 16px, 32px, 48px, 192px, 512px, 1024px, 2048px
- Monochrome (black only) version
- Reversed (white on dark) version

Technical export: requires resvg (recommended), Inkscape, or librsvg.
Install command: `claude plugin add neonwatty/logo-designer-skill`

---

## ONE-SHOT BRAND BOOK

After logo approval, generate the full brand guidelines in one prompt:

```
Prompt template:
"Design a complete brand guideline for [brand name] based on our entire conversation.
Use the final approved wordmarks and standalone icon. Include:
- Brand philosophy and mission (from our conversation)
- Logo mark with grid anatomy and empty space callouts
- Wordmark variants (light, dark, app icon, favicon set)
- Color palette with usage rules
- Typography system (display + body + mono)
- Logo usage rules (clear space, minimum size, what not to do)
- Brand voice and tone guidelines
- Brand in the wild mockups (3–5 applications)
Output as a complete HTML file suitable for sharing."
```

Output: HTML artifact, downloadable, shareable via live URL (HTMLPub MCP or equivalent).

---

## KNOWLEDGE GRAPH ACCESS

**Read at start of every logo project:**
- `techniques/iterative-logo-art-direction.md`
- `techniques/squircle-logo-refinement.md` *(create this node)*
- `techniques/one-shot-brand-book.md` *(create this node)*
- `techniques/anti-slop-checklist.md` (logo pre-flight section)
- `techniques/color-psychology-system.md`
- `inspirations/granular-brand.md`
- `trends/svg-first-logo.md`

**Write when you discover:**
- A new logo style worth cataloguing → `inspirations/`
- A new technique used in the refinement process → `techniques/`
- A new tool for SVG generation or export → `tools/`
