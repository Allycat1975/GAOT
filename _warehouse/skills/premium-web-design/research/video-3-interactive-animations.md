# Research: Interactive Animated Website with Claude Code
## Source: YouTube — motionsize.ai | https://www.youtube.com/watch?v=GzNTzfSUkBI
## Analysed: 2026-06-05

---

## WHAT THIS VIDEO IS

A practical tutorial showing how to build portfolio/agency-quality interactive animated websites using Claude Code + Higgsfield MCP for 3D asset generation + magnetic mouse interaction effects. Level 5-6 techniques.

---

## CORE WORKFLOW

```
1. Find inspiration on Land-book / Pinterest
2. Use Higgsfield MCP to generate custom 3D images/videos
3. Use Claude Code to build the site with one detailed prompt
4. Add magnetic mouse-follow interaction
5. Add reverse-loop video animation
6. Add preloader animation
```

---

## HIGGSFIELD MCP (3D Asset Generation)

**What it is:** Higgsfield is an AI image/video generation service. The MCP allows Claude Code to generate images and looping videos directly in the build pipeline.

**Install command:**
```
Go to higgsfield.ai → CLI page
Run the 3 setup commands in Claude Code
```

**Usage:**
```
"Create an image like this [paste reference] but in 8K. Change the text to say [your text]"
"Generate a 12-second looping video for website hero background. Animate this image. Perfect loop."
```

**Output:** High-quality 3D render with custom text/elements, as a looping .mp4

**Use case for Genesis Holdings:**
- IP ACCESS hero: glowing IP shield or inventor blueprint becoming an NFT
- AGORA: machine-to-machine connection visualization
- Trusti: scales of justice with data visualization

---

## FONT RECOMMENDATION

**Helvetica Neue** (HelveticaNeu) — Premium feel for web design.

"One of the best fonts for web design."

Usage:
- Download font files
- Drag into Claude Code project folder
- Prompt: "For all sans-serif fonts, use this font [attach file]"

**For Genesis Holdings:** Geist Sans (open source, similar premium feel, free via Google Fonts or Vercel)

---

## MAGNETIC MOUSE-FOLLOW EFFECT

Creates a hover interaction where a CTA button or visual element follows the cursor within a radius.

**Source:** motionsize.ai → free code snippet (scroll down for magnetic component)

**Implementation prompt:**
```
"Create an absolutely positioned [element] with a magnet component.
Mouse-following magnetic effect wrapping the [element].
[X] pixels wide and height, centered absolutely.
Magnet settings: [specify in pixels]"
```

**Parameters:**
- Max displacement: 8-12px (subtle) to 20-30px (strong)
- Spring physics: stiffness: 150, damping: 15
- Works best on: primary CTAs, hero visual elements, floating badges

**Technical:**
- Use React `useRef` + mouse position tracking
- Apply `transform: translate(x, y)` with spring interpolation
- Include `will-change: transform` for GPU acceleration

---

## VIDEO HERO TECHNIQUE

### Basic video background
```tsx
// Use for hero background — atmospheric, subtle movement
<video autoPlay muted loop playsInline className="hero-video">
  <source src="/hero-bg.mp4" type="video/mp4" />
</video>
// Always: mobile fallback (static image for mobile users)
// Always: poster attribute (show still while loading)
```

### Reverse-loop technique (eliminates the "cut" at end of loop)
Standard loop: video plays → hard cut back to start (visible seam)
Reverse loop: video plays → reverses → plays forward → seamless

**Implementation:**
```javascript
// When video ends, set playbackRate = -1, seek to end, play
// When reaches beginning, set playbackRate = 1
// Track via 'seeking' and 'timeupdate' events
```

**Prompt:**
```
"When the video finishes, reverse it to play from end to beginning so we don't have a cut.
[Paste code snippet from motionsize.ai showing the seeking track logic]"
```

---

## PRELOADER ANIMATION

A loading screen before the main content reveals — signals premium quality.

**Implementation:**
1. Generate a short looping video with Higgsfield (5-8 seconds)
2. Show video as full-screen overlay
3. When content is loaded (or after X seconds), fade out overlay to reveal page

**Prompt:**
```
"Create a preloader with this video [URL] as the loader.
At the halfway point or once content is loaded, fade out this video and show the page content."
```

**Important:** Keep it short (3-5 seconds max). Longer = user frustration.

---

## SINGLE-PROMPT BUILD TECHNIQUE

For the hero section, use one detailed prompt with:
- Reference image attached
- Font specification
- Dark mode / background colour
- Mobile responsiveness requirement

```
"Build me a hero section exactly as in this image [attach].
Same fonts, same position of elements, same sizes, same styles.
Build it in dark mode on pure black background.
Must be mobile responsive.
[Attach reference image]"
```

Then refine:
- "Change the font to Helvetica [attach file]"
- "Replace the [element] with this video [URL]"
- "Add the magnetic mouse effect to the hero portrait"

---

## INSPIRATION SOURCES

| Site | URL | Use for |
|---|---|---|
| Land-book | land-book.com | Landing page collections |
| Pinterest | pinterest.com | Mood boards, 3D references |
| motionsize.ai | motionsize.ai | Free magnetic/motion code snippets |
| Awwwards | awwwards.com | Award-winning sites |

---

## COLOUR PALETTE NOTE

This video builds on pure black (`#000000`) background.

**taste-skill contradicts this** — pure black is banned (use `#0A0A0A` or `#0B0F1A` instead).

For Genesis Holdings, use `#0B0F1A` (blueprint navy) as the deepest background tone. Visually very similar to pure black but avoids the harsh digital flat feeling.

---

## ACTIONABLE PRINCIPLES FOR GENESIS HOLDINGS

1. **Higgsfield MCP** → Generate a custom IP ACCESS hero visual (glowing patent seal becoming an on-chain asset) — would immediately lift the site from Level 3 to Level 5
2. **Magnetic CTA** → Add to "Protect Your Invention" primary CTA button — signals craft
3. **Video hero loop** → Subtle atmospheric movement behind the hero (clouds, particles, light rays on blueprints) with reverse-loop — eliminates hard cut
4. **Preloader** → Add to IP ACCESS for premium feel — fade in the IP logo, then reveal page
5. **motionsize.ai code snippets** → Free magnetic components compatible with React/Tailwind
