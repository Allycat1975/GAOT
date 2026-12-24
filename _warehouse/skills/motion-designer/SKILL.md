# SKILL: motion-designer
## Animation, Interaction, and Motion Design
### Version: 1.0 | Date: 2026-06-11
### Warehouse: genesis_holdings/_warehouse/skills/motion-designer/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `motion-designer` skill brings Genesis Holdings web and product interfaces to life through purposeful animation and interaction design. It manages the CodePen component library, specifies Framer Motion configurations for React builds, and implements Chase AI Level 5–7 motion patterns. It does NOT add animation for its own sake — every motion must communicate something.

**Outputs:** Framer Motion component configurations, GSAP scroll trigger specs, component selection from the library, animation briefs for the build team, interaction prototypes.

---

## WHEN TO USE THIS SKILL

Use `motion-designer` after:
- Static build is complete (do not animate before the shell exists)
- Copy is finalised (animated text must be final text)
- Creative Director has set Motion Intensity dial

Do NOT use `motion-designer`:
- Before the static build is complete
- For logo animation (that belongs to `logo-designer`)
- For copy writing (motion brief notes come from `conversion-copywriter`)

---

## CRITICAL RULES

```
1. MOTION MUST COMMUNICATE. Every animation must do one of:
   - Guide attention to something important
   - Illustrate how the product works
   - Create emotional resonance with the section's content
   - Confirm a user action
   If an animation does none of these, remove it.

2. ENTRANCE ANIMATIONS ≤ 400ms. Longer feels sluggish.
   Spring physics should match brand personality — not bouncy for professional brands.

3. PREFERS-REDUCED-MOTION. Every animation must have a graceful fallback.
   Users with motion sensitivity get immediate display, not broken layout.

4. LOAD SEQUENCE. Do not animate everything on page load.
   Above-fold elements get entrance animation. Below-fold loads before animating.

5. MOTION INTENSITY DIAL governs scope. At MI=4, only scroll reveals and hovers.
   At MI=7, full kinetic typography, magnetic CTAs, scroll narrative. Don't exceed the dial.

6. SECTION ANIMATIONS ILLUSTRATE CONTENT. Each body section animation
   should visually explain what that section says — not generic floating circles.
```

---

## THE COMPONENT LIBRARY

**Active Components** (ready to use, path: `IP ACCESS build\Webdesgn components sections and animations\`):

| Component | Type | Best Use | Notes |
|-----------|------|----------|-------|
| `expanding-flex-cards` | Layout/Interaction | Feature showcases, portfolio | Theme-switchable, hover expansion |
| `glass-button` | Button | Primary CTAs on dark backgrounds | Backdrop-blur glassmorphism |
| `infographic-roadmap` | Section | Onboarding steps, process flows | Auto-scroll, step buttons |
| `text-animation-inspired-by-apple-event` | Typography | Hero reveals, section headers | Word-by-word kinetic reveal |
| `editor-illustration` | Visual Asset | Hero sections, feature sections | SVG, check for customisation |

**Archive Library (28 components — select by name from zips):**

*Navigation & UI:*
- `animated-navigation-with-gsap-mix-blend-mode` — GSAP-powered nav with blend mode
- `apple-dock-navigation-barosmo` — macOS-style dock navigation

*Scroll & Layout:*
- `parallax-depth-cards` — depth-layered scroll parallax
- `change-direction-horizontal-to-vertical-swiper-slider` — Swiper.js direction change
- `view-transitions-theme-switch-showcase` — CSS view transition API demo

*Timeline & Infographic:*
- `2023-timeline-codepen-challenge` — responsive horizontal timeline
- `responsive-timeline-concept` — vertical timeline with animations
- `responsive-vertical-slider-with-clip-path-animation-swiper-js` — clip-path transitions

*Advanced Effects:*
- `shader-powered-3d-vortex` — WebGL shader background (Level 7 — requires specialist)
- `neural-network` — animated neural network visualization
- `self-generating-node-network` — particle node system
- `infinite-orbit-animation-with-css-trigonometry` — CSS trig orbit

*Cards & Interactions:*
- `card-hover` — hover reveal card interactions
- `info-cards-concept` — information card animations
- `timed-cards-opening` — sequence-timed card reveals

*Carousel & Lists:*
- `infinite-loop-carousel-with-faded-entry-and-exit` — smooth infinite scroll
- `you-can-scroll` — custom scroll behaviour

*Other:*
- `interactive-particle-logo` — cursor-reactive logo particles
- `push-button` — tactile button interaction
- `the-handbook-download-animation` — file download animation
- `login-signup-website-form` — animated form transitions

---

## FRAMER MOTION PATTERNS

**Standard Genesis Holdings motion system for React/Next.js:**

**Container variant (staggered children):**
```typescript
const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.1, delayChildren: 0.2 }
  }
}
const itemVariants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: "easeOut" } }
}
```

**Viewport-triggered section reveal:**
```typescript
<motion.div
  initial="hidden"
  whileInView="visible"
  viewport={{ once: true, margin: "-100px" }}
  variants={containerVariants}
>
```

**Hover scale (cards, not CTAs):**
```typescript
whileHover={{ scale: 1.02 }}
transition={{ duration: 0.2 }}
```

**Magnetic CTA (for Motion Intensity ≥ 6):**
```typescript
// Track cursor position, apply transform on hover
// Reference: motionsize.ai magnetic interaction pattern
const magneticOffset = { x: (cursor.x - center.x) * 0.3, y: (cursor.y - center.y) * 0.3 }
```

**Apple-style text reveal (word by word):**
```typescript
const words = text.split(" ")
return words.map((word, i) => (
  <motion.span
    key={i}
    initial={{ opacity: 0, y: 10 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ delay: i * 0.05 }}
  >
    {word}{" "}
  </motion.span>
))
```

**prefers-reduced-motion wrapper:**
```typescript
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches
const variants = prefersReducedMotion ? { hidden: {}, visible: {} } : standardVariants
```

---

## MOTION BRIEF FORMAT

For each section, the motion-designer produces a brief passed to the developer:

```
SECTION: [section name]
COMPONENT: [from library, or custom]
TRIGGER: [on-load / on-scroll / on-hover / on-click]
ANIMATION: [describe what happens in plain English]
DURATION: [in ms]
EASING: [easeOut / spring / linear]
ILLUSTRATES: [what does this animation communicate?]
REDUCED-MOTION: [what happens when prefers-reduced-motion is active]
```

---

## 2026 MOTION TRENDS TO APPLY

From `trends/natural-behavior-ar.md`:
- **Bendy buttons**: CTAs that physically react to the exact tap/click point — material bends toward where you press
- **Realistic shadows**: shadows that shift based on cursor position, creating depth
- Prototype reference: motionsize.ai bendy button interaction (already in premium-web-design skill)

From `trends/typography-led-design.md`:
- Kinetic type as primary hero treatment
- Word-by-word reveal on scroll
- Variable font weight animation on hover

From `trends/bento-grid.md`:
- Staggered bento card reveals with different delays per card
- Card hover: slight scale + shadow lift (not full elevation flip)

---

## KNOWLEDGE GRAPH ACCESS

**Read at start of every motion project:**
- `techniques/3-dial-system.md` (Motion Intensity dial)
- `trends/natural-behavior-ar.md`
- `trends/typography-led-design.md`
- `trends/bento-grid.md`
- `tools/framer-motion.md`
- `tools/gsap.md`
- `tools/motionsize-ai.md`
- `inspirations/apple-event-typography.md`

**Write when you discover:**
- A new animation pattern worth preserving → `techniques/`
- A new tool or library → `tools/`
- An emerging motion trend → `trends/`
