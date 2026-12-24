# Research: taste-skill — Anti-Slop Frontend Framework
## Source: github.com/Leonxlnx/taste-skill
## Analysed: 2026-06-05 | Stars: 52,000+

---

## WHAT IT IS

taste-skill is a collection of portable agent skills that eliminate AI-generated design tells from Claude Code output. "The Anti-Slop Frontend Framework for AI Agents." 52K+ GitHub stars.

Install:
```bash
npx skills add https://github.com/Leonxlnx/taste-skill
```

Or in Claude Code: paste the URL and say "install this skill."

---

## AVAILABLE SKILLS

| Skill | Use when... |
|---|---|
| `design-taste-frontend` | Default — new sites, landing pages, portfolios |
| `redesign-existing-projects` | Auditing and upgrading existing UIs |
| `high-end-visual-design` | Premium aesthetics, softer contrast |
| `minimalist-ui` | Editorial, restrained design language |
| `industrial-brutalist-ui` | Swiss typography, mechanical, data-dense |
| `gpt-taste` | GPT/Codex variant |
| `imagegen-frontend-web` | Generate design reference images |
| `brandkit` | Identity system + logo directions |

**For IP ACCESS:** Use `design-taste-frontend` (DESIGN_VARIANCE: 7, MOTION_INTENSITY: 6, VISUAL_DENSITY: 5)

---

## THE THREE-DIAL SYSTEM

```
DESIGN_VARIANCE  1–10   symmetric ←→ asymmetric
MOTION_INTENSITY 1–10   static ←→ cinematic
VISUAL_DENSITY   1–10   art gallery ←→ data cockpit
```

Set explicitly before building. Never leave at default.

---

## THE COMPLETE AI TELL LIST (BANNED)

### Visual / CSS
- Neon glows or outer radiance
- Pure `#000000` / `#FFFFFF` — use off-black/white
- Oversaturated accent colours (desaturate to ≤80% saturation)
- Excessive gradient text on large headers
- Custom mouse cursors
- **The AI-purple gradient** — the single most common AI tell

### Typography
- Inter as default typeface → use Geist, Outfit, Cabinet Grotesk, or Satoshi
- Serif as default (only for genuine editorial/luxury)
- Fraunces or Instrument_Serif as defaults
- Random serif words injected into sans headlines
- All-caps subheaders → use lowercase italics or sentence case
- Orphaned last line → use `text-wrap: balance`

### Layout
- Three equal-width feature cards — the most generic AI layout
- Centered hero with centered copy
- Full list as default `<ul>` when count > 5 → use cards, tabs, or grouped chunks
- `h-screen` → use `min-h-[100dvh]`
- Stacking 3+ consecutive image-text zigzag splits

### Content
- "Jane Doe" generic names
- Fake-precise numbers: `99.99%`, `50%` → use `47.2%`
- Filler verbs: "Elevate", "Seamless", "Unleash", "Revolutionize", "Next-Gen"
- Section-number eyebrows: `001 · Capabilities`
- Locale strips: `Lisbon, working with founders`
- Scroll cues: `↓ scroll`, `Scroll to explore`
- Decorative status dots
- Version footers on marketing pages
- Photo captions as decoration

### Motion
- "Cool" as animation justification — every animation must have: hierarchy, storytelling, feedback, OR state transition
- `window.addEventListener("scroll")` → use Motion `useScroll()` or GSAP ScrollTrigger
- `useState` for continuous scroll values → use Motion `useMotionValue` + `useTransform`
- More than one marquee per page
- Claiming high motion intensity but shipping static page

---

## HARD RULES (ZERO TOLERANCE)

1. **Em-dash (—) ban** — Completely forbidden everywhere. Use periods or commas.
2. **One accent colour per page** — Every CTA, badge, and interactive element.
3. **One theme per page** — No mid-scroll light/dark flips.
4. **Hero in viewport** — Headline ≤2 lines, sub-copy ≤20 words, CTA visible.
5. **Button labels one line** at desktop — No wrapping.
6. **WCAG AA contrast** — 4.5:1 minimum on all text.
7. **Eyebrows capped** — Max 1 per 3 sections. Count every `uppercase tracking` pattern.
8. **No three-equal-card rows** — Asymmetric grid, bento, zigzag, or carousel.
9. **Real images** — No div-based fake product UIs. Use image-gen or Picsum.
10. **One design system per project** — Don't mix Material with shadcn/ui.

---

## PREMIUM CONSUMER PALETTE BAN

For luxury/heritage briefs, the default AI palette is:
**warm beige + brass + oxblood + espresso** — THIS IS BANNED as a default.

Rotate to alternatives:
- Cold luxury: silver + chrome
- Forest: green + bone + amber
- Black-and-tan: sharp contrast
- Cobalt + cream
- Terracotta + slate
- Pure monochrome + saturated pop

---

## REDESIGN PRIORITY ORDER

When upgrading an existing site:
1. Font swap (highest impact, lowest risk)
2. Colour palette cleanup
3. Hover and active states
4. Layout and spacing refinement
5. Generic component replacement
6. Loading, empty, error states
7. Typography scale and spacing polish

---

## DESIGN SYSTEM CHOICES

| Brief | System | Install |
|---|---|---|
| Modern React | shadcn/ui | `npx shadcn@latest init` |
| Utility-first | Tailwind v4 | `npm install -D tailwindcss@next` |
| Accessible theming | Radix Themes | `npm install @radix-ui/themes` |
| Microsoft SaaS | Fluent UI | `npm install @fluentui/react-components` |
| IBM analytics | Carbon React | `npm install @carbon/react` |

**For IP ACCESS:** Tailwind v4 + Framer Motion + Phosphor Icons (already in use; upgrade the palette and typography only)

---

## MOTION PATTERNS

### Sticky-Stack (GSAP + ScrollTrigger)
Cards pin to viewport top and stack as user scrolls. Use for "How It Works" steps.
```javascript
// start: "top top", pin: true
// Every card except last pinned
```

### Horizontal-Pan (GSAP)
Vertical scroll drives horizontal movement. Use for timeline/history sections.
```javascript
// start: "top top", end: "+=${distance}", scrub: 1
```

### Scroll-Reveal Stagger (Motion)
Lightweight entry animations.
```tsx
whileInView={{ opacity: 1, y: 0 }}
initial={{ opacity: 0, y: 24 }}
transition={{ staggerChildren: 0.1 }}
```

---

*Full source: github.com/Leonxlnx/taste-skill | MIT License*
