# SKILL: brand-strategist
## Brand Identity and Positioning Generator
### Version: 1.0 | Date: 2026-06-01
### Warehouse: genesis_holdings/_warehouse/skills/brand-strategist/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `brand-strategist` skill enables an agent to generate a complete brand identity package for a new IP venture — from name to positioning to visual language. It is purpose-built for projects graduating through the IP ACCESS Launchpad and for Genesis Holdings brands in the early commercialisation stage.

**Outputs:** Name candidates, logo concept directions, colour palette, typography pairing, tagline, positioning statement, and initial brand voice guidelines — all grounded in the venture's IP, target market, and Game B principles.

---

## WHEN TO USE THIS SKILL

Use `brand-strategist` when:
- A project is going through the IP ACCESS agentic workflow (pre-Launchpad)
- A new JvC company needs its founding brand identity
- A brand needs repositioning after a pivot or new market entry
- The Guardian asks for brand options before committing to a name

Do NOT use `brand-strategist` when:
- The brand name is already legally protected and registered (don't suggest alternatives)
- The task is logo design execution (this generates concepts, not final artwork)
- The task is a full marketing strategy (use market-development avatar)

---

## CRITICAL RULES

```
1. NAMES MUST BE AVAILABLE. Flag that every name suggestion requires trademark
   clearance before use. Never present a name as "cleared" or "safe."

2. GAME B BY DESIGN. Brand identity must reflect regenerative principles —
   no extractive language ("dominate," "crush," "capture"), no zero-sum framing.
   Empowerment, collaboration, and equitable value are the brand's DNA.

3. GLOBAL SOUTH SENSITIVITY. IP ACCESS serves innovators worldwide. Brand concepts
   must not embed cultural specificity that excludes non-Western audiences.
   Test every name: can it be pronounced in Mandarin, Arabic, Swahili, Portuguese?

4. IP COHERENCE. The brand identity must reflect the actual IP being protected,
   not a marketing fantasy. If the PPA claims a specific technical mechanism,
   the brand should suggest that mechanism — not contradict it.

5. TAGLINE HONESTY. A tagline must describe what the product actually does.
   Aspirational claims ("the world's greatest X") are not permitted.
   Functional claims ("root-zone water delivery") are preferred.

6. STRUCTURED OUTPUT ONLY. This skill always returns valid JSON matching the
   BrandIdentityPackage schema below. No prose wrappers.
```

---

## BRANDIDENTITYPACKAGE SCHEMA

```json
{
  "nameSuggestions": ["string × 3-5"],
  "nameRationale": ["one-line rationale per name"],
  "logoConcepts": ["string × 2-3"],
  "colorPalette": {
    "primary": "#hex",
    "secondary": ["#hex", "#hex"],
    "rationale": "why these colours for this domain"
  },
  "fontPairings": ["Heading: X; Body: Y"],
  "tagline": "5-10 word functional tagline",
  "positioningStatement": "For [audience] who [need], [brand] is [category] that [benefit].",
  "brandVoice": {
    "tone": "e.g. direct, empowering, technically credible",
    "avoid": ["list of words/phrases that break brand voice"],
    "exemplarSentence": "A sample sentence in the brand voice"
  },
  "trademarkNote": "Standard disclaimer that all names require clearance"
}
```

---

## SKILL OPERATIONS

### Operation 1: GENERATE_BRAND_IDENTITY

**Trigger:** Agentic workflow branding step, or "Generate brand identity for [project]"

**Inputs required:**
- Invention title
- Problem being solved
- Core solution / mechanism
- Target audience
- Keywords
- Domain (tech / agri / health / food / protocol / other)

**Steps:**
1. Analyse the invention domain and target market
2. Identify the core emotional and functional promise of the IP
3. Generate 4-5 name candidates: 1 literal/functional, 1 abstract/metaphorical, 1 coined word, 1-2 from the inventor's context
4. For each name: check basic pronounceability across major world languages (mental test)
5. Design logo concept directions that reflect the technical domain and Game B principles
6. Select a colour palette that communicates trust + innovation in the domain
7. Pair fonts: a strong display font for the brand mark + a readable body font
8. Write a tagline that states what the product DOES, not what it HOPES to be
9. Write a positioning statement following the format precisely
10. Define brand voice: 3 words that describe the tone, 5 words to avoid
11. Return complete BrandIdentityPackage JSON

---

### Operation 2: REPOSITION_BRAND

**Trigger:** "Reposition [brand] for [new market/stage]" or after a major pivot

**Inputs required:**
- Existing brand name and identity (if any)
- What has changed (market, product, audience, stage)
- What must stay the same (locked brand elements)

**Steps:**
1. Review existing identity
2. Identify which elements survive the pivot (name? colour? values?)
3. Generate revised positioning statement and tagline
4. Suggest evolution of visual language (don't start from scratch unless necessary)
5. Return updated BrandIdentityPackage JSON with a `changesFromPrevious` field

---

## INSTALLATION

Copy to adapter skills directory:
```
_warehouse/skills/brand-strategist/ → adapters/claude-local/skills/brand-strategist/
```

---

*brand-strategist skill | v1.0 | Genesis Holdings Warehouse | 2026-06-01*
