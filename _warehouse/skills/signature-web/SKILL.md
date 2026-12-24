---
name: signature-web
description: >-
  Design and build award-grade, motion-rich landing pages, marketing sites, and
  hero/web experiences that look bespoke rather than templated. Use this whenever
  someone wants a website or landing page that should "win an Awwwards", "go
  wild", "look unique", "stand out", "wow", be "revolutionary", or feel like a
  premium agency built it — and whenever the work calls for scroll animations,
  GSAP, smooth scrolling, a hero moment, a preloader, generative/canvas/WebGL
  effects, or a from-scratch redesign of a generic-looking site. Trigger it even
  if the user only says "make me a landing page for X" but the product is
  ambitious or the bar is clearly high. This extends the general frontend-design
  skill specifically for high-craft, high-motion, single-page web experiences
  where being memorable is the point.
---

# Signature Web

A workflow for producing web experiences that a design jury — or a discerning
founder — would actually stop on. The job is not "a nice landing page." It is a
page with a point of view, one unforgettable moment, and craft in the details,
delivered as working code.

**Read `frontend-design` first if it's available** — its principles on palette,
type, structure, and self-critique are the foundation. This skill adds the layer
that turns a good-looking page into an award-targeting one: the conceptual
thinking, the counter-positioning, the signature interaction, and the
motion + verification workflow.

---

## The one distinction that governs everything

There is a difference between **award-*looking*** and **award-*winning***, and
keeping them separate is the whole game.

- *Award-looking* = excellent execution of patterns everyone has seen: a slick
  dark theme, a horizontal-scroll section, big type, tasteful fades. Impresses a
  client. It is a high B.
- *Award-winning* = a **novel pattern executed excellently**, anchored in an idea
  specific to this subject, with one piece of bespoke craft that can't be
  reverse-engineered in an afternoon.

When you finish a draft, ask yourself honestly which one you built. If it's
"award-looking," say so plainly to the user and push further — that honesty is
what unlocks the better version. Polishing a cliché harder never crosses the gap;
only a different idea does.

---

## Workflow

Move through these in order. Most of the value is created in phases 0–2, *before
any code* — the thinking is the work. Do this in your head / a scratch plan and
only surface a direction to the user once you believe it'll delight them.

### Phase 0 — Absorb, including what to avoid

Read every source the user gave: copy, content docs, UX notes, brand constraints.
Then read the thing they *don't* always hand you on purpose: **what the category
already looks like.** If they shared the current site or a competitor, study it.
If they didn't, picture the convention of the space (every crypto site is dark
neon; every AI startup is a purple gradient; every law firm is navy serif). You
need the convention clearly in view, because the unique angle usually lives in
opposition to it.

If a real reference is provided (a site, a designer, a video), **mine it for
philosophy, not pixels.** Extract the *principles* — "this designer worships
negative space and quiet precision" — not the surface. Copying a reference's look
produces a knockoff; absorbing its values produces something new in the same
spirit.

### Phase 1 — Find the thesis by counter-positioning

The strongest unique angle is frequently the **opposite of the category default**,
*when the default works against the brief's actual goal.* This is the highest-
leverage move in the whole skill.

Worked example: a Web3 IP platform whose entire pitch was *trust*. The category
convention is dark, dense, neon-on-black. But that aesthetic reads as "casino,"
which actively undermines trust. So the winning move was to go the other way
entirely — light, warm, literary, spacious, like a museum or a Tokyo design
studio. The differentiation *was* the refusal to look like the category. A juror
scrolling 200 dark crypto sites stops on the one that looks like none of them.

So: name the page's single job (here, *engender trust*), name the convention,
and check whether the convention serves that job or fights it. If it fights it,
inverting the convention is your thesis. State the thesis in one sentence: "a
trust platform that looks nothing like Web3." Everything downstream serves it.

(Counter-positioning is a tool, not a law. If the brief pins a direction, follow
it exactly — the brief's words always win.)

### Phase 2 — Build a conceptual spine

A thesis needs a spine: **one organizing metaphor that the visuals and motion
all serve**, so nothing is decoration. The spine is what makes a page feel
authored rather than assembled.

Worked example: the same platform's function was *an idea growing into a funded
venture*. The spine became a seed growing into a tree — and five stages of the
real product process were mapped onto five Japanese concepts (種 seed → 信 trust →
育 nurture → 場 the place → 実 fruit). That single metaphor then dictated the
signature (a plant that grows as you scroll), the section markers, the copy
framing, and even the smooth-scroll choice (frictionless = effortless growth).
Depth like this — philosophy tied to the product's actual mechanism — is exactly
what juries reward over surface polish, and it's the part an imitator can't copy.

Pressure-test the spine: does it connect to what the product genuinely *does*? A
metaphor that's merely pretty is weaker than one that's *true*.

### Phase 3 — Plan tokens and name the ONE signature

Now do the `frontend-design` two-pass plan: a compact token system (4–6 named
hex colors; 2+ deliberate typefaces with real roles — a characterful display
used with restraint, a body face, a utility/mono for data; a layout concept with
quick ASCII wireframes). Derive every later decision from this plan.

Then, the part this skill insists on: **identify the single signature moment** —
the one bespoke thing the page is remembered by, the screenshot that would travel.
It should *embody the spine*. Prefer something genuinely hard to clone: a
scroll-driven generative `<canvas>` system, a kinetic type treatment, an earned
light/dark inversion, a WebGL hero. "Big number + label + gradient" is the
template answer; only use it if it's truly best. See
`references/motion-stack.md` for the engine behind generative signatures.

### Phase 4 — Critique the plan before building

Run the plan through one filter: *would I produce roughly this for any similar
brief?* If yes, it's a default, not a choice — revise it and say what changed and
why. Specifically avoid the three AI-default clusters unless the brief asked for
one: (1) cream + high-contrast serif + terracotta; (2) near-black + single acid
accent; (3) broadsheet hairline columns. They show up regardless of subject,
which is exactly why they read as generated.

Spend your boldness in **one** place — the signature — and keep everything around
it quiet and disciplined. Two competing wow-moments cancel each other out.

### Phase 5 — Build

Produce a self-contained, working page. The technical stack (GSAP +
ScrollTrigger + Lenis smooth scroll), a reusable skeleton, and copy-pasteable
implementations of the preloader, reveal system, custom cursor, magnetic buttons,
velocity skew, and the scroll-driven canvas engine all live in
**`references/motion-stack.md`** — read it before writing motion code.

Make motion *mean* something: the effect should map to the subject (smooth scroll
= "frictionless"; a growing system = "scaling"; an inversion = a turning point).
Scattered effects that would fit any site read as AI-generated — cut them.

Hit the quality floor without announcing it: `prefers-reduced-motion` respected
(animations off, end states shown, preloader skipped), responsive to ~360px,
visible keyboard focus, no hover-only reveals on touch. Watch CSS specificity —
type-based and element-based selectors fighting over padding/margins is a common
self-inflicted bug.

### Phase 6 — Render, critique, fix, re-verify

**Never ship a page you haven't looked at rendered.** Source that reads fine can
overflow, mis-layer, clip, or throw. Use the bundled script:

```bash
pip install playwright --break-system-packages -q && python -m playwright install chromium   # once
python scripts/shoot.py /path/to/page.html                 # full page, sliced for viewing
python scripts/shoot.py page.html --reduced                # all sections visible statically
python scripts/shoot.py page.html --sel "#hero" --at 2600  # specific section / mid-animation
```

Then `view` the PNGs and critique your own work like a design lead: overflow,
contrast, rhythm, whether the signature actually reads, mobile, motion-on vs
reduced. Fix what's weak and re-shoot. The script also reports console/page
errors — **treat any as a blocker.** Only present to the user once it survives
this loop. (A picture is worth 1000 tokens; this step catches what reading code
never will.)

---

## Recurring principles

- **Motion embodies meaning.** The single best motion decision is usually smooth
  scroll (Lenis) because it makes everything feel intentional and expensive. Past
  that, every animation should earn its place by reinforcing the idea.
- **Earned contrast beats ambient drama.** One inversion or one loud moment, set
  against restraint, hits far harder than a page that's loud throughout.
- **Type is identity, not delivery.** The display face should be a choice for this
  subject. Serifs can signal trust/humanity where grotesques signal engineered/
  cold — pick on purpose.
- **Copy is design material.** Generic copy makes a design feel as templated as
  generic layout. Write from the user's side of the screen, plainly and
  specifically (see `frontend-design`).
- **Restraint is the craft.** Like Chanel's mirror: before finishing, remove one
  thing. Minimal directions live or die on spacing, type, and detail precision.

---

## When NOT to reach for this

This is for memorable, motion-rich, single-page *experiences*. It's the wrong
tool for a data dashboard, an internal admin tool, a settings screen, a plain
form, a documentation site, or a quick utility component — there, clarity and
convention beat spectacle, and `frontend-design` (or just clean defaults) is the
better fit. If the user explicitly wants something minimal or fast-and-plain,
honor that; don't impose a preloader and a canvas on a page that wants to be
quiet.

---

## Bundled resources

- `references/motion-stack.md` — the GSAP + Lenis technical scaffolding, the
  scroll-driven canvas engine, and an anti-pattern checklist. Read before writing
  motion code.
- `scripts/shoot.py` — headless render + screenshot + console-error report for
  the phase-6 critique loop. Read its header for usage.
