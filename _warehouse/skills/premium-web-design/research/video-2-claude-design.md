# Research: Claude Design — Design Systems, Prototypes & Claude Code
## Source: YouTube — Chris | https://www.youtube.com/watch?v=8GXvgxKPATk
## Analysed: 2026-06-05 | Duration: ~60 minutes

---

## WHAT THIS VIDEO IS

A practical walkthrough of Claude Design (Anthropic's new design tool) — specifically: how to extract a design system from an existing code repository, prototype with that design system, and hand off the output to Claude Code for actual implementation. Uses an app called "Orchestrate" (agent orchestration platform) as the case study.

---

## WHAT IS CLAUDE DESIGN

Claude Design is Anthropic's dedicated design tool. It can:
- Create prototypes (similar to Lovable/Bolt)
- Build slide decks and templates
- Create animations and videos
- **Most importantly: extract design systems from code repositories**

Access: claude.ai/design (or equivalent)

---

## CORE WORKFLOW: CODE → DESIGN SYSTEM → PAGE → CODE

```
Existing website/app code
        ↓
Claude Design: "Set up design system"
Import: GitHub repo OR drag frontend folder + logo/font assets
        ↓
Claude Design extracts: typography, colours, components, spacing, brand voice
Design system documented as markdown (like Google Stitch's design.md)
        ↓
Claude Design: Create new page/prototype USING that design system
(SEO page, comparison page, landing page, feature page)
        ↓
Share → "Hand off to Claude Code" → Copy prompt + design URL
        ↓
Claude Code (local) builds the page following the design system
        ↓
Automate: Claude Desktop Routines → daily SEO page build
```

---

## DESIGN SYSTEM EXTRACTION

**What Claude Design extracts from your codebase:**
- Typography: font families, sizes, weights, tracking, line-height
- Colour palette: primary, secondary, semantic (error/success), surface colours
- Component library: buttons, inputs, cards, nav, tabs
- Spacing and radius system
- Brand voice guidelines
- Iconography and logo assets
- Elevation and shadow system

**Quality check:** For "Orchestrate", Claude Design extracted:
- Correct Helvetica Neue weights and tracking
- Correct card UI that matched the actual app
- Landscape photography style definition: "warm foreground + cool sky, full rounded LG"
- "One photograph carries the brand" — generated from one hero image
- Components that closely matched the actual UI

**Import options:**
- GitHub repository link (reads selected files, not entire codebase)
- Drag and drop frontend subfolder
- Add fonts, logos, and assets manually
- Notes field for manual design direction

**Recommended for larger codebases:** Attach a frontend-focused subfolder only.

---

## THE TWEAKS PANEL

Claude Design generates an interactive Tweaks Panel based on what's being designed:
- Headline variations (A/B test different headlines without re-prompting)
- Table density (compact / comfortable)
- Section visibility (toggle sections on/off)
- Codex brand colour accent
- "Decide for me" — Claude selects optimal tweaks

**Use case for Genesis Holdings:** Build one master page template with Tweaks Panel → Guardian can adjust without code changes.

---

## DESIGN TO CODE HANDOFF

1. In Claude Design: Share menu → "Hand off to Claude Code"
2. Choose: local coding agent OR Claude Code on web
3. Gets a prompt: "Fetch this design file, read this README, implement relevant aspects"
4. Paste that prompt into Claude Code local session
5. Claude Code builds the page following the design system

**What Claude Code deviates from design:**
- Reuses existing site navbar (correct behaviour)
- Skips tweaks panel (correct)
- May have styling errors on first pass — fix with follow-up prompt

**Tip:** Add instructions to the handoff prompt:
"Use the current website top navbar. Add a dropdown section called [name]."

---

## AUTOMATION: CLAUDE DESKTOP ROUTINES

After building the template page, automate content generation:

```
Claude Desktop → Routines → New Routine
Name: "Daily SEO Page Build"
Task: "Research new SEO pages. Choose top 3 by search traffic potential.
       Outline content using the [template] page as template.
       Build 3 new pages inside this project following same conventions."
Schedule: Daily at 9:00
Project: [your project folder]
```

**Result:** Platform builds SEO content pages automatically, following your exact design system, every day.

**Use case for IP ACCESS:** Daily "Inventor spotlight" or "IP category" pages following the IP ACCESS design system.

---

## COMPARISON WITH GOOGLE STITCH

| Feature | Claude Design | Google Stitch |
|---|---|---|
| Design system extraction | From code/assets | From prompts/references |
| Output format | Design system markdown + visual | design.md file |
| Prototyping | Yes — interactive | Yes — visual canvas |
| Claude Code handoff | Native (share menu) | Manual copy of design.md |
| Best for | Existing code projects | New projects from scratch |
| Cost | Part of Claude subscription | Free |

**Recommended workflow:**
- **New Genesis ventures:** Start in Google Stitch → get design.md → import into project
- **Existing Genesis ventures:** Use Claude Design on existing code → extract + evolve

---

## DESIGN SYSTEM DOCUMENT FORMAT

Claude Design exports a markdown design system. Structure:
```markdown
# Design System: [Brand Name]

## Typography
- Display: [font], [size], [weight], [tracking]
- Heading: ...
- Body: ...
- Mono: ...

## Colours
- Background: ...
- Surface: ...
- Accent: ...
- Semantic: ...

## Components
- Button: [styles]
- Input: [styles]
- Card: [styles]

## Brand Photography
- Style: [e.g., "warm foreground + cool sky, full rounded LG"]
- One photograph carries the brand

## Brand Voice
- Tone: [confident/terse/etc]
- Avoid: [buzzwords]
```

---

## ACTIONABLE PRINCIPLES FOR GENESIS HOLDINGS

1. **Extract IP ACCESS design system** using Claude Design → produces authoritative design.md for all future work
2. **SEO automation** — build the IP ACCESS comparison pages template → automate "IP type X vs IP type Y" pages
3. **Tweaks Panel** — Guardian can adjust hero headline, section visibility without needing developer
4. **Design system first** — any new Genesis venture should start with design system extraction before building pages
