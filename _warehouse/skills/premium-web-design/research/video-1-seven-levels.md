# Research: 7 Levels of Claude Code Front-End Design
## Source: YouTube — Chase AI | https://www.youtube.com/watch?v=1PXFAFMgdns
## Analysed: 2026-06-05 | Duration: ~38 minutes

---

## WHAT THIS VIDEO IS

A practical progression framework for improving Claude Code frontend design output from beginner slop to level-5/6 handcrafted quality. Uses a SaaS app called "Argus" (social media intelligence) as the case study through all 7 levels.

---

## THE 7 LEVELS

### Level 1: The Beginner — "Just prompting"
- Result: Purple gradients, centered layout, generic "dark and techy" template
- Why it fails: No design direction given. Claude defaults to AI tells.
- Skills to build: Descriptive prompts, framework vocabulary, basic design taste
- **Key insight:** "If you don't know what right looks like, Claude Code can't figure it out"

### Level 2: The Skilled — "Using skills"
- Bring in anti-slop skills (taste-skill, UI UX Pro Max — 52K stars on GitHub)
- Install: `/plugin marketplace add` or paste URL into Claude Code
- Result: Better typography, colour variety, hover effects — but still clearly AI-built
- Skills to build: Evaluate output with a designer's eye, turn critique into prompts
- **Key insight:** Skills alone have a ceiling. You still need to know what you're looking for.

### Level 3: The Visual Director — "Show, don't tell"
- Give Claude screenshots from reference sites rather than describing in words
- Reference sites: **Awwwards**, **godly.website**, **Pinterest**, **Dribbble**
- Find a site you like → screenshot multiple sections → dump into Claude Code
- "Make it look like this" is your prompt
- Skills to build: Curating visual references, combining multiple sources
- **TRAP: The Vibe Gap** — Screenshots capture the look, not the code. Claude gets ~50% there.
- **Key insight:** Combine references from multiple sites. Take the best from each.

### Level 4: The Cloner — "Get the actual code"
- Don't just screenshot — reverse-engineer how reference sites are built
- ctrl+U → view source → understand the techniques powering the design
- Through cloning, you learn: GSAP patterns, CSS techniques, motion libraries
- Skills to build: Reading others' code, understanding what produces effects you like
- **Key insight:** Cloning teaches you vocabulary you didn't know existed

### Level 5: The Customiser — "Original character"
- Add the details that signal "crafted" rather than "generated":
  - **Loading animation** — brief hesitation before text appears gives weight
  - **Typography upgrade** — swap to Google Fonts, not default Inter
  - **Scroll ticker** — horizontal marquee as section divider/border
  - **Counter animations** — numbers counting up from zero
  - **Lighting sweeps** — subtle shimmer over key text
  - **Glassmorphism cards** — backdrop-blur, transparent surfaces
  - **Scroll progress bar** — top of page
- "Claude, do a web search for best practices for [specific element], then suggest improvements"
- Skills to build: Seeing what's missing, asking Claude to research specifics
- **Key insight:** Most users won't notice individual details, but together they create coherence and the feeling of craft.

### Level 6: The Creative Director — "Outside tools + iteration"
- Use visual canvas tools alongside Claude Code:
  - **Google Stitch** (free, Google) — upload screenshots, get redesign variants
  - **paper.design** — component-level visual editing
  - **pencil.dev** — real-time canvas inside VS Code/cursor
  - **Figma** — traditional, still relevant for components
- Workflow: Design in Stitch → screenshot result → bring back to Claude Code
- Skills to build: Iteration cadence, combining AI design tools with Claude Code
- **Key insight:** This is where creative expression happens. Level 6 = you're finally in the driver's seat.

### Level 7: The Architect — "The frontier"
- Three.js, custom WebGL, GLSL shaders
- Mouse-reactive, scroll-driven, immersive 3D experiences
- $15-50K agency-level sites (Awwwards winners, Igloo website)
- **TRAP: The Performance Trap** — Beautiful 3D at 12fps is worse than no 3D
- Not achievable solo today with AI — this is team-level art
- **Key insight:** The ceiling keeps rising. The best builders are always pushing it higher.

---

## TOOLS REFERENCED

| Tool | URL | Purpose |
|---|---|---|
| Awwwards | awwwards.com | Award-winning premium sites |
| godly.website | godly.website | Infinite scroll inspiration |
| Pinterest | pinterest.com | SaaS landing page mood boards |
| Dribbble | dribbble.com | UI/component design |
| 21st.dev | 21st.dev | React component library |
| Google Stitch | stitch.withgoogle.com | Visual redesign ideation |
| paper.design | paper.design | Component-level editing |
| pencil.dev | pencil.dev | Real-time canvas for VS Code |
| Google Fonts | fonts.google.com | Typography upgrade source |
| UI UX Pro Max skill | github.com/nextlevelbuilder/ui-ux-pro-max-skill | Anti-slop Claude skill |

---

## THE ARGUS FINAL DESIGN (Level 5-6 output)

The final Argus site demonstrated several techniques to note:

**Visual style:**
- Dark mode with atmospheric painted background (AI-generated art — clouds, water, birds)
- Left-aligned asymmetric hero
- Massive uppercase headline "SEE WHAT'S NEXT"
- Warm coral/terracotta accent colour (#E07B5A range)
- Subtle loading animation before content appears
- Horizontal marquee ticker at bottom of hero (feature list as scroll divider)
- Glassmorphism cards in features section
- Counter animation (numbers counting up)
- Subtle lighting sweep effect on key headline words

**Typography:**
- Custom Google Font (not default Inter)
- Heavy weight, tight tracking on hero
- Left-aligned, not centered

**Key copywriting pattern:**
- "Now accepting early access" pill as eyebrow
- "Trending intelligence you haven't seen." (bold emphasis on last 2 words)
- Email input + CTA in horizontal row

---

## ACTIONABLE PRINCIPLES FOR GENESIS HOLDINGS

1. **IP ACCESS is at Level 2-3 currently.** The taste-skill changes got it to level 2. Needs visual cloning work to reach level 5.
2. **Reference sites to clone for IP ACCESS:** Search "IP law firm website", "legal tech dark mode", "fintech investment platform" on Awwwards + Dribbble
3. **Immediate upgrade:** Typography (Geist/Cabinet Grotesk), loading animation, glassmorphism on portfolio cards
4. **The vibe gap is real** — screenshots + prompts alone won't get IP ACCESS to unique. Need to reverse-engineer 2-3 reference sites that have the right feel.
