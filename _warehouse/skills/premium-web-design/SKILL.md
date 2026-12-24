# SKILL: premium-web-design
## Anti-Slop Frontend Framework for Genesis Holdings Ventures
### Version: 1.0 | Date: 2026-06-05
### Warehouse: genesis_holdings/_warehouse/skills/premium-web-design/
### Status: ACTIVE
### Authority: Video research (3 videos) + taste-skill repo + ARIA UX Study

---

## WHAT THIS SKILL DOES

`premium-web-design` enables any agent to build, audit, or redesign a website for any Genesis Holdings venture so that it looks handcrafted rather than AI-generated. It operationalises three sources of design authority into a single repeatable framework:

1. **taste-skill** (github.com/Leonxlnx/taste-skill) — Anti-slop rules, three-dial system, pre-flight checklist
2. **7 Levels of Frontend Design** (Chase AI) — Progression model from generic to unique; cloning, visual references, outside tools
3. **Claude Design + motionsize workflows** — Design system extraction, atmospheric heroes, magnetic interactions, 3D assets

**Sister skills:** [[ux-psychology]] for behavioral architecture. Always run `ux-psychology` before `premium-web-design` on any user-facing page.

---

## WHEN TO USE THIS SKILL

Use `premium-web-design` when:
- A Genesis Holdings venture is launching or redesigning a website
- Current site looks "clearly made by AI" (purple gradients, centered hero, equal feature cards)
- A new page is being added to an existing site
- The Guardian asks for a website to look "unique" or "mission-critical"
- Any site must serve multiple user archetypes simultaneously

---

## THE THREE-DIAL SYSTEM

Before touching any code, set explicit values:

| Dial | Range | IP ACCESS setting | Meaning |
|---|---|---|---|
| `DESIGN_VARIANCE` | 1–10 | **7** | Asymmetric layouts, offset grids, not centered |
| `MOTION_INTENSITY` | 1–10 | **6** | Staggered reveals, magnetic CTAs, scroll-driven |
| `VISUAL_DENSITY` | 1–10 | **5** | Breathing room + data richness for investors |

Dials gate every layout, animation, and spacing decision. Never ship without setting them explicitly.

---

## BRIEF INFERENCE PROTOCOL

Before writing a line of code, output a one-line design read. Example:

> "Reading this as: Legal IP protection infrastructure for non-technical inventors + sophisticated investors. Blueprint palette. Authority + approachability. NOT crypto/DeFi."

This prevents purple gradients and centered mesh heroes (the #1 AI tell).

---

## THE 7 LEVELS (REFERENCE MODEL)

| Level | Name | You're here when... | Key unlock |
|---|---|---|---|
| 1 | Beginner | Just prompting, no references | Build design vocabulary |
| 2 | Skilled | Using skills/frameworks | Evaluate output with designer's eye |
| 3 | Visual Director | Showing screenshots | Curate from Awwwards, godly.website, Pinterest, Dribbble |
| 4 | Cloner | Reverse-engineering reference sites | Get the underlying code, not just screenshots |
| 5 | Customiser | Adding original character | Loading animations, typography, glassmorphism |
| 6 | Creative Director | Outside tools (Stitch, Figma, paper.design) | Iterate visually, then bring back to Claude |
| 7 | Architect | WebGL, shaders, 3D | Team-level art — not yet achievable solo |

**IP ACCESS target level: 5-6**

---

## DESIGN SYSTEM: GENESIS BLUEPRINT PROFESSIONAL

This is the recommended design system for all Genesis Holdings ventures. Each venture can rotate the accent colour; the structure stays constant.

### Colour Tokens

```css
/* Blueprint Professional — Core */
--bg-base:         #0B0F1A;   /* Deep blueprint navy */
--bg-surface:      #111827;   /* Elevated surface */
--bg-surface-2:    #1A2333;   /* Card/panel */
--border-subtle:   #1E2D40;   /* Blueprint grid line */
--border-default:  #2A3F5C;   /* Card border */

/* Text */
--text-primary:    #EFF6FF;   /* Cool white, tinted blue */
--text-secondary:  #8B9AB5;   /* Blueprint grey */
--text-muted:      #4A5568;   /* Disabled / placeholder */

/* IP ACCESS Accent Palette */
--accent-orange:   #FF7B35;   /* Patent orange — inventor warmth */
--accent-teal:     #2DD4BF;   /* Blockchain / digital */
--accent-blue:     #3B82F6;   /* Trust / institution */

/* Never use pure #000000 or #FFFFFF */
/* Desaturate all accents to ≤ 80% saturation */
```

### Typography System

```css
/* Headings — Geist Sans or Cabinet Grotesk */
--font-heading: 'Geist', 'Cabinet Grotesk', 'Inter', sans-serif;
/* Body — Inter */
--font-body: 'Inter', sans-serif;
/* Technical/blockchain data — JetBrains Mono */
--font-mono: 'JetBrains Mono', 'Fira Code', monospace;

/* Scale */
--text-hero:   clamp(3.5rem, 7vw, 7rem);    /* Hero headline */
--text-display: clamp(2.5rem, 5vw, 5rem);   /* Section headings */
--text-xl:     1.5rem;
--text-lg:     1.125rem;
--text-base:   1rem;
--text-sm:     0.875rem;
--text-xs:     0.75rem;

/* Weights */
--weight-black:    900;  /* Hero headlines */
--weight-bold:     700;
--weight-semibold: 600;
--weight-medium:   500;
--weight-regular:  400;

/* Tracking */
--tracking-hero:  -0.04em;  /* Tight for large headers */
--tracking-label: 0.08em;   /* Loose for uppercase labels */
```

### Layout Architecture

```
NEVER:
- Three equal-width feature cards (replace with bento, zigzag, or asymmetric)
- Centered hero with centered copy (use asymmetric left-aligned)
- Full-page gradient mesh as background (use blueprint grid texture)
- Eyebrow labels on every section (max 1 per 3 sections)
- Em-dashes (—) anywhere — use periods or commas

ALWAYS:
- min-h-[100dvh] not h-screen
- Asymmetric hero: 60/40 or 55/45 split
- At least 4 different layout patterns across 9 sections
- One accent colour locked per page
- WCAG AA contrast on all text
```

---

## HERO PATTERN: BLUEPRINT ATMOSPHERIC

The signature Genesis Holdings hero. Replaces the default centered gradient mesh.

```
Layout:     60% left text / 40% right visual asset
Background: Blueprint grid texture (CSS, not image) + deep navy base
Headline:   Left-aligned, 2 lines max, massive (clamp 4rem–7rem)
            Tight letter-spacing (-0.04em)
            Strong weight (800–900)
Sub-copy:   ≤ 20 words, ≤ 2 lines, text-secondary colour
CTAs:       2 max. Primary (accent-orange solid), Secondary (outline)
            Both left-aligned, not centered
Animation:  Staggered entry — headline → sub-copy → CTAs (0.1s delays)
            Framer Motion whileInView or initial/animate
Right side: Floating visual — inventor blueprint, glowing IP shield,
            or atmospheric artwork. Can be static SVG, lottie, or video loop.
```

### Blueprint Grid Background (CSS)

```css
.blueprint-grid {
  background-color: var(--bg-base);
  background-image:
    linear-gradient(var(--border-subtle) 1px, transparent 1px),
    linear-gradient(90deg, var(--border-subtle) 1px, transparent 1px);
  background-size: 60px 60px;
  background-position: -0.5px -0.5px;
}
/* Add subtle radial glow at hero focal point */
.blueprint-glow {
  background: radial-gradient(ellipse 80% 60% at 30% 50%, rgba(59,130,246,0.08) 0%, transparent 70%);
}
```

---

## MOTION PATTERNS

### Staggered Entry (Framer Motion — lightweight)
```tsx
const container = { hidden: {}, show: { transition: { staggerChildren: 0.12 } } };
const item = { hidden: { opacity: 0, y: 24 }, show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] } } };
```

### Magnetic CTA Button
```tsx
// Wrap primary CTA — cursor pulls the button toward mouse
// Use spring physics: stiffness: 150, damping: 15
// Max displacement: 8px
```

### Scroll-Reveal Cards
Use Motion `whileInView` with `once: true` and `amount: 0.2`. Never use `window.addEventListener('scroll')`.

### Loading / Preloader
For maximum premium feel: fade-in preloader with platform wordmark, fade out to reveal hero. Subtle, not flashy.

---

## COMPONENT PATTERNS

### Feature Section (ANTI-PATTERN: 3 equal cards)
Instead use bento grid with mixed sizing:
```
[ Large card 2/3 width ] [ Small card 1/3 ]
[ Small 1/3 ] [ Small 1/3 ] [ Small 1/3 ]
```

### Cards
- Use glassmorphism sparingly for overlay cards: `bg-white/5 backdrop-blur-md border border-white/10`
- NOT flat cards with no depth
- Add box-shadow: `shadow-[0_0_30px_rgba(59,130,246,0.08)]`

### Marquee/Ticker
Use for: technical credentials, contract addresses, partner logos, feature lists
One per page maximum. Place as section divider.

### Wallet Connection (IP ACCESS specific)
Never style as a threat. Use invitation framing:
- Three-stage: Explain → No-wallet guidance → Connected state
- Connected: show as identity badge, not raw hex address

---

## INSPIRATION SOURCES

When you need visual references for Claude:
1. **Awwwards.com** — Award-winning sites (Sites of the Day/Month)
2. **godly.website** — Infinite scroll of premium designs
3. **Dribbble** — SaaS landing pages, UI kits
4. **Pinterest** — Broad collection, good for color/typography mood
5. **21st.dev** — React component library with premium examples
6. **Land-book** — Website collections for landing page patterns
7. **motionsize.ai** — Motion/interaction reference code

**For IP ACCESS specifically search:** "IP law firm website", "blockchain infrastructure", "legal tech", "fintech dark mode", "patent office design"

---

## TOOLS WORKFLOW (Level 6)

When visual iteration is needed:
1. **Google Stitch** (stitch.withgoogle.com) — Free visual canvas for redesign ideation. Give it screenshots, get design variants. Copy back to Claude Code.
2. **paper.design** — Component-level visual editing
3. **pencil.dev** — Real-time canvas inside VS Code / Claude Code
4. **Claude Design** — Extract design system from existing code → apply to new pages

### Claude Design Workflow
```
1. Open Claude Design → Set up design system
2. Import code repository OR drag frontend folder
3. Review extracted: typography, colours, components, spacing
4. Create new page/prototype using that design system
5. Share → Hand off to Claude Code → Build locally
6. Automate via Claude Desktop Routines
```

---

## NON-NEGOTIABLE RULES (from taste-skill)

These are hard bans. Zero tolerance:

1. **Zero em-dashes (—)** — Use periods or commas instead
2. **One accent colour per page** — Locked across all CTAs, badges, interactive elements
3. **One page theme** — No mid-scroll light/dark flips
4. **Hero in viewport** — Headline ≤ 2 lines, sub-copy ≤ 20 words, CTA visible without scroll
5. **No three equal-width feature cards** — Use asymmetric grid, bento, or zigzag
6. **No centered hero** — Asymmetric left-aligned only (exception: manifesto pages)
7. **WCAG AA on all text** — 4.5:1 contrast minimum
8. **No scroll cues** — Users know how to scroll
9. **Max one marquee** per page
10. **Every animation justified** — hierarchy, storytelling, feedback, or state transition. "Cool" is not a justification

---

## PRE-FLIGHT CHECKLIST

Run before any site goes to the Guardian for review:

- [ ] Em-dash count = 0
- [ ] Eyebrow labels ≤ ceil(sectionCount / 3)
- [ ] Hero in viewport (≤2-line headline, ≤20-word sub, CTA visible)
- [ ] One theme (dark/light/auto), locked page-wide
- [ ] One accent colour locked
- [ ] Shape radius system unified
- [ ] Button/form/hero contrast ≥ WCAG AA
- [ ] CTA labels fit one line at desktop
- [ ] No three-equal-card rows
- [ ] Section layout diversity (≥4 patterns for 9+ sections)
- [ ] No `window.addEventListener('scroll')` — use Motion/ScrollTrigger
- [ ] Reduced motion respected (`prefers-reduced-motion`)
- [ ] No AI tells: purple gradients, Inter default, fake-precise numbers, filler verbs
- [ ] Real images provided (no div-based fake UIs)
- [ ] Typography: not Inter as sole font, not centered uppercase on every section
- [ ] Mobile: single-column collapse explicit, `min-h-[100dvh]` not `h-screen`
- [ ] Footer: copyright year correct, privacy + terms links present
- [ ] Copy audit: no generic names, no fake stats, no buzzwords

---

## GENESIS HOLDINGS APPLICATION GUIDE

Each Genesis venture gets the same structural framework with rotated accent:

| Venture | Accent | Personality |
|---|---|---|
| IP ACCESS | Patent Orange `#FF7B35` | Authority + inventor warmth |
| AGORA | Signal Teal `#00E5C3` | Machine-to-machine, precision |
| Partii | Stage Amber `#FFAD00` | Energy + entertainment |
| Trusti | Valuation Gold `#F0B429` | Trust + financial precision |
| ROOT-IV | Grove Green `#22C55E` | Growth + regenerative |
| Archimedes | Blueprint Blue `#3B82F6` | Engineering + precision |
| Civium | Democracy Red `#EF4444` | Civic + democratic |
| Yes Pleez | Warm Coral `#FB7185` | Approachable + service |

---

## RESEARCH SOURCES

Full research documents in this skill's `/research/` folder:
- `video-1-seven-levels.md` — Chase AI: 7 Levels of Frontend Design
- `video-2-claude-design.md` — Chris: Claude Design + design system workflows
- `video-3-interactive-animations.md` — motionsize.ai: 3D heroes, magnetic effects
- `taste-skill-framework.md` — Full taste-skill rules, dials, anti-tells, pre-flight
- `aria-ux-study-summary.md` — Link to ux-psychology skill

---

*This skill is for Genesis Holdings ventures only. Guardian approval required before adding to Warehouse.*
*Built: 2026-06-05 | Guardian: Alastair Finlayson-King*
