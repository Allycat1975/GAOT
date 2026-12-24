---
name: creative-quality-gate
description: "Mandatory quality gate for ANY creative or generative output across Genesis Holdings — images, video, copy, code, UI, financial models, legal drafts. Two halves: a pre-generation routing gate (is this the right approach before spending the generation at all) and a post-generation scoring gate (6 weighted dimensions, hard pass floors, binary Fatal Flags). No output is 'accepted' on vibes, and no generation is attempted on a shotgun basis. Established 2026-07-02 after a real production failure caught it in review, not before delivery; extended same day with the pre-generation half after a second real gap surfaced."
license: Genesis Holdings internal — Board-approved standard, not project-specific
---

# Creative Quality Gate (CQG)

## Why this exists

During production of the theofrest.digital beta showcase video, six AI-generated
reference stills were produced and initially marked "accepted." On review, four of
six had material defects the initial pass missed entirely — including one asset whose
whole point was to visualize a *fair, unequal* distribution mechanism, but which
instead rendered as a symmetrical pattern that visually communicates the opposite:
equal distribution for everyone. That asset had been approved anyway. Separately, all
six were generated on a different rendering engine than the existing approved canon,
producing a visible style break that would have been obvious to any external viewer —
and this was not checked before generation, only noticed after.

Neither failure was a taste problem. Both were process failures: output was accepted
because it existed and looked superficially fine on a single narrow check ("does it
have a cartoon face"), not because it was verified against its own brief.

**The standing principle:** rigorous, mandatory, documented quality control on every
generative output is not overhead — it is the moat. Anyone can generate content.
Verifying that generated content actually says what it was supposed to say, matches
what it has to sit beside, and would read correctly to a viewer with zero inside
context is what turns "AI output" into "output no one can tell was reviewed by
anything less than a professional studio." That differentiation compounds; it cannot
be copied by a competitor who is only comparing prompts.

This skill is modelled directly on the Peer Review Board's paper rubric
(`_peer_review/REVIEW_RUBRIC.md`) — the same recursive-integrity principle applies:
Genesis Holdings' own instruments (rigor, verification, refusal to accept on vibes)
are applied to its own creative output, not just its academic output.

---

## PRE-GENERATION ROUTING GATE

Added the same day as Dimension 6, after a second gap: catching a bad asset in review
is better than shipping it, but it's still waste — better to not generate the bad
asset at all. Before spending any generation call, answer these four questions. This
is not bureaucracy for its own sake; each question maps directly to a real failure
mode from this session.

**1. Will this generation actually move the needle, or is it a shotgun attempt?**
Don't fire a prompt and see what comes back hoping it's closer. State in advance what
specific, named defect this generation is meant to fix, and how the prompt change
addresses that defect specifically — not generally. ("Try again with more detail" is a
shotgun. "Previous attempt showed 6 equal-width spokes communicating equal split; this
attempt names 3 conduits with explicit relative widths and named destination pools" is
not.)

**2. Is the underlying approach even capable of the result, or does the task need
routing to a different tool first?** Diffusion image/video models are unreliable at
precise structural relationships — exact counts, exact relative proportions, exact
node-edge graphs — even when the prompt states them clearly, because that's a
generation-time semantic request, not a guaranteed structural constraint. If the asset
requires **provable structural accuracy** (a specific number of connected nodes,
specific relative values, a diagram where the relationships themselves are the point),
**specify the exact structure deterministically in the brief before generating** —
name every node and every connection's relative weight in the prompt itself, the way a
diagram spec would, rather than describing the desired impression and hoping the model
infers the correct structure. This is the same routing logic already established for
diagrams elsewhere in the warehouse (`imagegen` skill's Diagram Boundary: structured
diagrams get their structure fixed deterministically before any polish pass is
applied) — it applies here for the same reason.

**2a. Have you actually checked the current model roster, or are you defaulting to
whatever you already have working this session?** A real failure caught mid-session:
after establishing flux/dev and gpt-image-1 as working tools, every subsequent
generation defaulted to one of those two — including for jobs where a fundamentally
better-suited model was already known and never tried. This is a habit failure, not a
capability failure, and it's exactly the kind of thing a routing gate exists to catch.
**Before generating, name at least one model outside whatever's already been used
this session and state explicitly why it was or wasn't chosen.** Known roster as of
2026-07-02 (confirm current pricing/availability, this list will age):

| Model | fal.ai ID | Known strength |
|---|---|---|
| Flux/dev | `fal-ai/flux/dev` | Cheap, solid general-purpose, weak on precise multi-element relational structure |
| Flux 2 Pro | `fal-ai/flux-2-pro` | Strong photorealistic material/texture quality, same relational-structure weakness as flux/dev |
| Flux Pro Kontext | `fal-ai/flux-pro/kontext` | Image-to-image editing — the right tool for modifying an existing asset, not generating new composition |
| GPT-Image-1 | `fal-ai/gpt-image-1/text-to-image` | Prioritizes instruction-following over raw visual polish — better than Flux at multi-node structure, still not reliable at exact proportional relationships |
| **Nano Banana 2** | `fal-ai/nano-banana-2` | Explicitly reasons about composition and spatial relationships *before* rendering, character consistency for up to 5 people — likely the strongest available option for exactly the structural-accuracy problem this session kept failing at. Untested here as of this writing — should be the first thing tried next time this problem recurs, not the fourth. |
| Grok Imagine (image) | `xai/grok-imagine-image` | Highly aesthetic images, xAI. **Validated 2026-07-03**: handled a multi-tree/shared-network forest composition (4 distinct trees, merged glowing root system, proof-object at base) in both a cybernetic and a gouache-adjacent register, using the same prompts flux/dev and gpt-image-1 had already been tried on — noticeably stronger compositional coherence for this specific content family than either. Still shares the general weakness of merging connections into one shared path rather than N distinctly separate, differently-weighted ones — hasn't yet solved the precise fairness-differentiation requirement, just handles the surrounding composition better than prior attempts. |
| Grok Imagine (video) | `xai/grok-imagine-video` | Text-to-video and image-to-video via the same family |
| Wan 2.6 | `wan/v2.6/text-to-video`, `wan/v2.6/image-to-video` | HD video up to 15s with native audio and built-in character consistency — worth checking against Kling/Veo/Sora for any actual beat-length video generation, not just stills |

This table will go stale — the actual discipline is the habit of checking, not this
specific list. Update it whenever a new model is tried or a better one is found.

**3. Is this an edit or a new composition, and does that change the tool?** Sequential
image-to-image editing on an existing canon asset (proven this session) is the right
tool for *modifying* an existing scene — removing a face, shifting lighting. It is not
reliably the right tool for *adding new compositional elements* that don't exist in
the source image (e.g. additional distinct trees). A composition that requires new
structural content should be treated as a fresh generation against a deterministic
spec (question 2), with continuity to canon handled as a separate subsequent edit
pass — not forced into a single edit instruction on an image that doesn't contain the
needed elements to begin with.

**4. Has the domain fact-check (Dimension 6) already happened, or would this
generation be attempting to depict something we haven't actually verified?** Research
the real thing before writing the prompt, not after the image comes back wrong. If a
render references real science, real law, real mechanism design, or real math,
confirm what's actually true first.

**Only proceed to generation once all four have a specific, stated answer — not a
shrug.** If the honest answer to question 1 is "I'm not sure this will help," that's
the gate working as intended: stop and reconsider the approach instead of spending the
generation.

---

## Scope

Applies to **any** creative or generative deliverable, before it is presented as
"final," "accepted," or "ready for the Guardian" — regardless of medium:

- Images, video, animation, motion graphics
- Copy, VO scripts, marketing content
- UI/UX designs, mockups, prototypes
- Code generated to implement a creative spec (e.g. a landing page section)
- Financial models, valuation narratives, pitch decks
- Legal/IP drafts (PPAs, licensing language) generated against a template or brief

If it was generated against a brief and a human will see it, it goes through this gate
before delivery.

---

## THE SIX DIMENSIONS

Score each 0–10. This is not a vibe check — walk the actual brief and verify each
point literally, the way a compliance audit works, not the way a first impression
works.

**Added 2026-07-02, same day as the first five:** a real gap surfaced within hours of
this gate going live. A "Mycelium" network visual passed Conceptual Accuracy (a naive
viewer would correctly read "glowing network") but was never checked against what a
mycorrhizal network actually *is* — real ones are documented (Simard et al.) as
scale-free graphs connecting multiple distinct trees to each other, with flow-volume
represented by connection thickness between named nodes. What was generated instead
was a single point radiating light into empty space with nothing at the other end —
pretty, and would satisfy a naive viewer, but a mycologist, or any academic reviewer,
would immediately say "that's not a mycorrhizal network." Worse, a single radiating
hub with nothing else depicted visually implies centralized distribution, which is
close to the opposite of the platform's own "no central owner" thesis — a failure
Conceptual Accuracy alone did not catch, because that dimension only asks what a naive
viewer understands. This gate's own audience includes academics. Naive-viewer
comprehension was never going to be sufficient by itself.

### Dimension 1: Continuity (CO) — weight 15%
Does this output match the established visual/verbal/structural fingerprint of
everything it must coexist with? Same rendering engine or a deliberate, signed-off
pivot? Same brand voice as the rest of the copy it sits beside? Same architectural
pattern as the surrounding code?

| Score | Descriptor |
|---|---|
| 9–10 | Indistinguishable from the existing approved canon in engine/voice/pattern, or a pivot that was explicitly proposed and signed off before generation. |
| 7–8 | Minor, non-obvious variance an average viewer wouldn't flag. |
| 5–6 | Noticeable variance a careful viewer would flag, but not glaring. |
| 3–4 | Obvious to any viewer on direct comparison; would need explaining. |
| 0–2 | Different engine/voice/pattern entirely, undisclosed, unexplained. |

### Dimension 2: Brief Adherence (BA) — weight 15%
Walk the brief's explicit, named requirements one by one. Is each literally present?
Count objects. Check named attributes (thickness, color, quantity, wording). This is
the dimension most often skipped in favor of "looks about right."

| Score | Descriptor |
|---|---|
| 9–10 | Every explicit requirement verifiably present. |
| 7–8 | All major requirements present; one minor secondary detail soft. |
| 5–6 | One named requirement missing or wrong. |
| 3–4 | Multiple named requirements missing or contradicted. |
| 0–2 | Output does not reflect the brief in any verifiable way. |

### Dimension 3: Conceptual Accuracy (CA) — weight 25%
Would a first-time audience member, with zero inside context, understand the
*intended meaning* — or would they understand something else, or the opposite? This
is the dimension that catches the most dangerous failure mode: technically compliant,
semantically wrong. A symmetrical "fair split" diagram that reads as "everyone gets
the same amount" passes Dimension 2 (the requirement said "show a split") but fails
here completely, and this is worse than an ugly but honest miss — an ugly miss gets
caught and reworked; a confident, polished, wrong message can ship as-is and actively
misinform whoever sees it. This dimension asks what a *naive* viewer understands —
Dimension 6 below asks the harder, complementary question of what an *expert* viewer
would find credible, because those two audiences can be misled in opposite
directions: a naive viewer can get the right general idea from something a domain
expert would immediately reject.

| Score | Descriptor |
|---|---|
| 9–10 | A naive viewer would state the intended meaning back correctly, unprompted. |
| 7–8 | Correct meaning is inferable with the label/caption present. |
| 5–6 | Ambiguous — could be read the intended way or another way. |
| 3–4 | A naive viewer would more likely infer something adjacent but wrong. |
| 0–2 | A naive viewer would infer the opposite or a materially false claim. |

### Dimension 4: Register & Tone (RT) — weight 15%
Does the emotional temperature, formality, and sensory quality match the brief's
specified register — not just its literal keywords? (E.g., a hex code for "warm
vermilion" being present doesn't guarantee the *mood* reads warm rather than alarming;
"professional" copy can still read glib.)

| Score | Descriptor |
|---|---|
| 9–10 | Mood matches brief precisely, confirmed by re-reading with fresh eyes. |
| 7–8 | Close; one element (lighting, word choice, pacing) slightly off-register. |
| 5–6 | Recognizable but noticeably off — e.g. reads colder/warmer/younger/older than intended. |
| 3–4 | Wrong register — would need a rewrite/re-render, not a touch-up. |
| 0–2 | Opposite valence of what was intended (e.g. danger/urgency where warmth/safety was required). |

### Dimension 5: Scale & Context (SC) — weight 10%
Is there enough surrounding context for the output to be usable in its real
environment? An image floating with no environment, a paragraph with no argument
around it, a UI mockup with no navigation context, a financial figure with no stated
methodology.

| Score | Descriptor |
|---|---|
| 9–10 | Fully grounded — scale, environment, and context all legible. |
| 7–8 | Minor ambiguity, easily resolved by adjacent material. |
| 5–6 | Noticeably under-contextualized; needs a caption or companion asset to work. |
| 3–4 | Cannot be deployed standalone without significant added context. |
| 0–2 | Meaningless or misleading without context that doesn't exist yet. |

### Dimension 6: Domain/Expert Fidelity (DF) — weight 20%
Would a genuine subject-matter expert in whatever domain the output visually or
verbally references — a mycologist, a cryptographer, a game theorist, a patent
attorney, an economist — find this credible, or would they immediately spot it as
wrong? This is not the same question as Dimension 3. A naive viewer and a domain
expert can be misled in opposite directions: something can communicate the right
general idea to a layperson while still misrepresenting the real mechanics of the
thing it borrows its metaphor from. This matters most exactly where it's easiest to
skip — anything referencing real science, real law, real mathematics, or real
mechanism design, for an audience that includes people who actually know the domain
(academics reviewing a paper-adjacent asset, a patent attorney reviewing IP language,
an economist reviewing a tokenomics claim).

| Score | Descriptor |
|---|---|
| 9–10 | A genuine domain expert would find this an accurate, credible depiction. |
| 7–8 | Minor simplification an expert would forgive as reasonable creative license. |
| 5–6 | An expert would flag it as imprecise but not embarrassing. |
| 3–4 | An expert would identify a specific, nameable inaccuracy. |
| 0–2 | An expert would immediately reject it as a well-known misconception or outright wrong — e.g. a mycorrhizal-network visual with no second organism depicted, or a ZK-proof visual that shows the private data in plain view. |

---

## FINAL SCORE

```
FINAL_SCORE = 0.15×CO + 0.15×BA + 0.25×CA + 0.15×RT + 0.10×SC + 0.20×DF
```

**Pass:** FINAL_SCORE ≥ 7.5 AND every dimension ≥ 6.0 AND zero Fatal Flags.

Anything else is **REJECTED** — back for rework, not shipped with caveats. There is no
"accept with notes" outcome. A rejected asset either gets a new generation/revision
pass or gets explicitly killed; it does not get quietly waved through because deadline
pressure exists. (If deadline pressure genuinely requires shipping an imperfect asset,
that is a Guardian-level call to make explicitly, not a default.)

---

## FATAL FLAGS

Binary. Any single Fatal Flag blocks acceptance regardless of the weighted score.

| Code | Condition | Real example from this session |
|---|---|---|
| F1-CONTINUITY | Visually/verbally uses a different production engine/voice than the canon it must sit beside, undisclosed | Six theforest.digital reference stills generated via a different model than the approved canon, not caught before generation |
| F2-INVERT | Output communicates the semantic opposite of, or a materially different claim than, what was intended | An "Algorithm" beat meant to show fair *unequal* distribution rendered as a symmetrical pattern reading as equal distribution |
| F3-FACT | Contains a factual or brand error — wrong figure, wrong name, wrong hex code, wrong ticker | N/A this session, but this is the class of error a locked brand fact (e.g. `$SAP`, vermilion `#CF4A2C`) getting silently overwritten would fall into |
| F4-MISREP | Uses or references a real person, product, partnership, or deal that does not reflect current reality | Considered and correctly excluded: a partnership video for a deal that fell through — using it would have misrepresented an active partnership that no longer exists |
| F5-OFFBRIEF | Ignores an explicit, named constraint from the brief entirely, not just imperfectly | E.g. a "no text in image" instruction violated with baked-in text |
| F6-RIGHTS | Uses an asset without clear rights to use it in the intended context | Stock/licensed footage used outside its license terms |
| F7-EXPERT | A genuine domain expert would identify this as a well-known misconception or outright factually wrong, especially where the actual audience includes such experts | A "Mycelium" visual with a single glowing point and no second organism depicted — real mycorrhizal networks connect distinct trees to each other; this would read as embarrassingly wrong to any ecologist, and this platform's audience includes academics |

---

## PROCESS

1. **Generate/produce** the asset against the brief.
2. **Score it against all six dimensions before calling it done** — not after a
   stakeholder flags a problem. Write the score down; do not eyeball it silently.
   Use the review record format below. Dimension 6 (Domain/Expert Fidelity) requires
   actually knowing or looking up how the referenced domain really works — do not
   score it from vibes any more than the others.
3. **Check Fatal Flags** independently of the weighted score — a high score with one
   Fatal Flag is still a reject.
4. **If it passes:** mark accepted, note the score in the relevant project doc/memory.
5. **If it fails:** identify which dimension(s) failed and why, specifically — not
   "needs work" but "Dimension 3, Conceptual Accuracy: symmetrical layout communicates
   equal split, needs asymmetric conduit widths." Feed that directly into the next
   prompt/revision. Do not regenerate blind and hope.
6. **Log the rejection** — a rejected-and-reworked asset with a documented reason is
   valuable institutional memory; a silently-redone asset with no record teaches the
   next session nothing.
7. **Rework vs. kill — and kill means delete the file, not just label it.** If the
   defect is fixable by editing forward from what exists (missing element, wrong
   color, wrong lighting), that's REJECTED — rework. If the output is in a
   fundamentally different medium/register than the established canon — not a wrong
   detail but a wrong foundation — that's REJECTED — kill, and the artifact itself
   must be removed from the working directory, not left sitting alongside real
   candidates. A wrong-medium asset left in a shared folder is context pollution: it
   invites building on a foundation that can't be fixed, and it wastes the next
   reviewer's (human or AI) time figuring out why it's there. The **written record**
   of what was tried and why it was killed belongs in the project doc/memory — the
   **pixels** do not belong in the folder.

### Review record format

```
ASSET: [name/description]
BRIEF: [what was actually requested, verbatim or summarized precisely]
PRODUCED VIA: [tool/model/engine]

DIMENSION SCORES:
  CO (Continuity):            [0-10] — [one-line justification]
  BA (Brief Adherence):       [0-10] — [one-line justification]
  CA (Conceptual Accuracy):   [0-10] — [one-line justification]
  RT (Register & Tone):       [0-10] — [one-line justification]
  SC (Scale & Context):       [0-10] — [one-line justification]
  DF (Domain/Expert Fidelity):[0-10] — [one-line justification, cite the real-world fact checked against]

FINAL SCORE: [weighted calculation]

FATAL FLAGS: [None / F#-CODE: description]

VERDICT: [ACCEPTED / REJECTED — rework / REJECTED — kill]

IF REJECTED, SPECIFIC FIX REQUIRED:
  [Exactly what must change, tied to the failing dimension(s)]
```

---

## Relationship to existing warehouse skills

This gate does not replace any existing skill's own process — it sits underneath all
of them as the final check before delivery:

- **creative-director**'s pre-flight audits and cold-read gates (Typeframe, Creative
  Brief) should run this rubric as their last step, not a separate informal look.
- **logo-designer**, **conversion-copywriter**, **motion-designer**,
  **premium-web-design** — any output from these skills goes through this gate before
  being presented as final, using the medium-appropriate reading of each dimension.
- **imagegen / filmmaking-avatar work** (the trigger for this skill) — every
  generated still or beat is scored individually before being called "accepted,"
  never batch-approved on a single narrow check.
- **ip-drafter** and any legal/financial generative work — Dimension 3 (Conceptual
  Accuracy) and Fatal Flag F3-FACT are the ones most likely to bite here; a
  correctly-formatted PPA clause that says the wrong thing is worse than an
  obviously-incomplete one.

---

## Governance status

Instituted by direct Guardian mandate, 2026-07-02, with explicit instruction to raise
this to Genesis Group Board level as a portfolio-wide standard — see
`boards/SKILL_NOTIFICATION_CREATIVE_QUALITY_GATE.md`. Per the Board Charter's
Authority Matrix, warehouse additions are a Board-level (Guardian + CEO alignment)
decision; a direct Guardian mandate satisfies that bar. This is not a project-specific
technique — it applies to every company and every venture in the portfolio.

*Review and update: whenever a real production failure reveals a gap this rubric
didn't catch — add the failure mode as a new Fatal Flag or dimension note, the way
F1-CONTINUITY and F2-INVERT above were both added directly from this session's actual
failures, not hypothesized in advance.*

---

## FILM ADDENDUM (moving image — added 2026-07-03)

Still-image scoring above is necessary but not sufficient for **film**. When the
deliverable moves, score these four additional dimensions (each 0–10, same pass floors:
≥6 each, weighted average with the six above ≥7.5), plus two film Fatal Flags. Applies
to any clip or cut produced under [[ai-filmmaking]].

| Dim | Name | Question | Fails when… |
|---|---|---|---|
| F-A | **Motion Meaning** | Does the motion illustrate the beat's line/intent, or is it idle? | Generic "bobbing"/drift that conveys nothing (the seed-bob failure) |
| F-B | **Cut Continuity** | Do shots hold continuity across the cut — character, colour, world, and no morph? | Background morphs between shots; character/costume jumps; engine/style mismatch across a cut |
| F-C | **Audio Sync & Layering** | Is audio synced to picture, and are the six sound layers present (not just VO+music)? | Foley/ambience absent; music undips VO; hero SFX off the beat; VO timing adrift |
| F-D | **Pacing & Transition** | Do beats land on the VO timing, and are transitions clean (no freeze, no jump)? | Freeze-pad hangs; dissolve into a static frame; beat drifts off its VO window |

**Film Fatal Flags (block acceptance regardless of score):**
| Code | Condition | Real example |
|---|---|---|
| F8-IDLE | Motion is generic idle with no relation to the beat's meaning | The "bobbing seed" |
| F9-MORPH | Background/scene morphs between what should be continuous shots | v2 seed beat before the shared-background fix |

**Verification rule for film (non-negotiable):** never score a clip from its job status.
Pull the file, check the full frame count (catch silent truncation), and extract
start/mid/end frames (or watch it) to confirm the motion actually happened. "COMPLETED"
is not evidence — a 0.45s "completed" LoRA had actually errored; a "completed" clip can
be a static hold.
