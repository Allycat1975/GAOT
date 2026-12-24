---
name: ai-filmmaking
description: "End-to-end AI filmmaking production methodology for Genesis Holdings — the proven pipeline for producing premium narrative video (explainers, brand films, spots) from concept to finished cut using generative models. Built 2026-07-03 from the theforest.digital beta-film production, hardened by real failures and fixes. Covers style-lock via LoRA, meaningful motion via start/end frames, seamless continuity via shared-background zoom, character locking via multi-reference, and assembly to a voiceover spine. Pairs with creative-quality-gate, fal-platform-engagement, ai-art-style-vocabulary."
license: Genesis Holdings internal
---

# AI Filmmaking Production

## What this is

The battle-tested, end-to-end method for producing a premium narrative film with
generative AI — proven by producing the theforest.digital public-beta film (96s,
character-driven, voiceover-led) from nothing to a cut the Guardian approved. Every
technique here was earned against a real failure in that session; the failures and
their fixes are documented so the next production skips the dead ends.

**The governing principle, learned the hard way:** generative models are a high-speed
engine, not a director. The output differential that separates FOREST's films from
everyone else's comes from the *directorial discipline applied around the models* —
continuity control, meaningful motion, ruthless verification — not from the models
themselves. Anyone can prompt. The moat is the method.

This skill sits underneath the [[creative-quality-gate]] (nothing ships unscored),
draws models/mechanics from [[fal-platform-engagement]], and pulls style vocabulary
from [[ai-art-style-vocabulary]]. It feeds, and is fed by, the
[[filmmaking-knowledge-graph]] and the Filmmaking Avatar.

---

## THE PIPELINE (phase order)

```
0. CONCEPT & CANON      → lock ontology, palette, characters, voice BEFORE generating
1. VOICEOVER SPINE      → record/lock VO first; extract exact per-line timing
2. BEAT MAP             → map every VO line to a shot; decide the motion each shot needs
3. STYLE LOCK           → train a LoRA on approved canon stills (style continuity)
4. STILLS (per beat)    → generate each shot's key frame, character-locked by reference
5. MOTION (per beat)    → animate each still with MEANINGFUL motion (start/end frames)
6. ASSEMBLY             → cut to the VO spine, transitions, music duck, export
7. QC GATE + ITERATE    → score every asset; fix by targeted regen, never blind
```

The order matters. The single most common amateur mistake is generating pretty stills
before the VO and beat map exist, then discovering the motion has nothing to do with
the narration. **Lock the voice first. Everything hangs off its timing.**

---

## PHASE 0 — CONCEPT & CANON

Before a single generation: the ontology, palette, character designs, and voice must
be locked and written down. Generating against an unlocked brief is how you get a
male Planter when the character is a woman (a real F1-continuity failure this session).

- **Ontology / concept metaphor** — the world's rules and what each element *means*.
- **Palette** — locked hex values; the model will drift off-brand without them named.
- **Character bible** — each character's canonical reference image + a written list of
  its non-negotiable identifiers (hair, wardrobe, colour accents, props). You WILL
  need these as reference images later; a text description alone does not lock a
  character.
- **Voice** — the register (e.g. "Adult Pixar": Pixar-craft warmth, personality
  through motion and light, not cartoon faces).

## PHASE 1 — VOICEOVER SPINE

- Record or generate the final VO first. The film is built to it, not the reverse.
- **Extract exact per-line timing** (speech-to-text with word/segment timestamps —
  `fal-ai/elevenlabs/speech-to-text` returns word-level timing). This gives you the
  precise second-by-second window each shot must fill. This is non-negotiable and is
  what makes the final assembly land on the narration instead of drifting.

## PHASE 2 — BEAT MAP

- One row per VO line: `[start–end] | VO text | shot description | REQUIRED MOTION`.
- **Name the motion each shot must convey, tied to the words.** "Seed dims as VO says
  'easy for it to fade'" — not "seed idle." A shot whose motion doesn't illustrate its
  line is filler and reads as stock footage to a discerning viewer.
- Decide per beat: is this a character beat (needs the character), an infrastructure
  beat (concept/diagram), or an establishing/transition beat?

## PHASE 3 — STYLE LOCK (LoRA)

- Train a custom LoRA on the approved canon stills (`fal-ai/flux-lora-fast-training`,
  `is_style: true`, ~$2, ~2 min GPU time). This bakes the visual fingerprint into the
  model so every subsequent generation *starts* on-style instead of fighting toward it
  with prose. See [[fal-platform-engagement]] for the mechanics.
- **This is the highest-leverage single action in the whole pipeline.** It is the
  structural fix for the continuity failures that otherwise plague AI film (every shot
  looking like it came from a different film). Train once, reuse for the whole
  production.
- LoRA is architecture-specific (a Flux LoRA only works on Flux inference). Plan model
  choice accordingly.

## PHASE 4 — STILLS (character-locked)

- Generate each beat's key still. For anything containing a character, **drive it from
  the character's reference image**, do not describe it in prose and hope. Use a
  multi-reference model (`fal-ai/nano-banana-2/edit` with `image_urls`, or Flux Kontext)
  — Nano Banana 2 additionally reasons about spatial composition before rendering,
  which is why it wins for multi-element scenes.
- **Reference-lock, then verify against the character bible, before animating.** Count
  the identifiers (hair, wardrobe, accent colour, props). This is the step that catches
  the wrong-gender / wrong-outfit failures cheaply, before motion spend.
- For character edits (aging a design up, removing cartoon faces), use Kontext image-
  to-image on the original — it inherits the original's rendering fingerprint, which is
  far more continuity-safe than regenerating from scratch on a different engine.

## PHASE 5 — MOTION (the hard part, where most AI film fails)

Single-image image-to-video with a vague prompt produces **generic idle motion**
(the infamous "bobbing seed") that conveys nothing. The fixes, in order of power:

1. **START-FRAME → END-FRAME interpolation is the master technique.** Give the model a
   defined start state and a defined end state; it animates the transition *between
   them*, which forces the motion to be meaningful and specific. A seed that must fade:
   supply a bright start frame and a dim end frame → guaranteed, controlled fade. This
   is the single biggest lever for turning idle motion into storytelling motion.
   (`tail_image_url` on Kling; keyframe interpolation on other models.)
2. **Direct the motion to the VO line, specifically.** "Inner light flickers and dims
   like a guttering flame" — not "gentle motion."
3. **Lock the camera when the subject is the story.** Explicitly say "camera locked,
   background still, only the [subject] changes" to stop the model wandering.
4. **Camera moves (orbit, push-in, pull-back) are the models' strength** — reach for
   them for establishing/reveal beats. A pull-back that *reveals* is a real cinematic
   device the models do well from a single frame.

**Model routing for motion:** Kling 2.5/3.0 for fluid character motion + biomechanics;
Veo 3.1 for prompt adherence + native audio + establishing shots; Sora 2 for long-form
identity continuity. Confirm current IDs via [[fal-platform-engagement]] roster.

## PHASE 6 — ASSEMBLY

- Cut every clip to its beat-map window against the VO spine.
- **Transitions:** hard cuts are fine between distinct scenes; use a **crossfade
  dissolve (~1–1.2s)** where two shots should flow (and start it *while the outgoing
  shot is still moving* — a dissolve into a frozen frame looks amateur). A
  **match-on-action** cut (subject bends down → cut to what's on the ground) is the
  most invisible transition available.
- **Audio:** VO full and forward; music bed ducked underneath, and ducked *further*
  (to ~⅓) under beats that need quiet gravity (e.g. the ledger/rings moment).
- Export to the VO's exact total length.

## PHASE 7 — QC GATE + ITERATE

- Run [[creative-quality-gate]] on every asset. Score all six dimensions; never accept
  on "it completed" or on one shallow check.
- **When fixing, regenerate targeted, never blind.** State the specific defect and the
  specific prompt change that addresses it. "Previous showed X reading as Y; this names
  Z" — not "try again."
- Kill (delete) wrong-medium assets rather than editing forward from a bad foundation.

---

## THE TEN HARD-WON RULES (from real failures this session)

1. **Lock the voice first.** Timing drives everything downstream.
2. **Train the LoRA.** It is the structural cure for style discontinuity.
3. **Start/end frames, not single-image-and-hope.** This is how motion gets meaning.
4. **Shared background = seamless + no morph.** To transition two shots of a subject,
   make them one scene at two zoom levels (crop the wide for the close-up), not two
   independent generations — independent generations morph. (The seed-dims-then-rain-
   relights arc was built this way and it's why it's seamless.)
5. **Character = reference image, never prose.** Prose gave us a man instead of the
   woman Planter. References fixed it.
6. **Never freeze-pad to fill time.** A frozen last frame reads as the video hanging.
   Use the clip's natural length and let transitions bridge gaps.
7. **Never name a facial feature to negate it.** "No eyes" on an egg-shape produced
   eyes. Describe the subject as an object/phenomenon instead.
8. **Verify the actual output, never trust "completed."** A job status of COMPLETED
   with 0.45s inference was a silent failure; the "completed" LoRA had actually errored.
   Pull the real result and look at it / watch it.
9. **Check the model roster before defaulting.** Defaulting to whatever worked last
   burned the session on flux/dev when Nano Banana was the right tool all along.
10. **Show the prompt before spending.** Cost discipline and a chance to catch a
    mismatch before it's paid for.

---

## INTEGRATION

- **Before any generation:** [[creative-quality-gate]] pre-generation routing gate
  (right approach? right model? edit vs new? domain-checked?).
- **For model IDs, LoRA training, reference conditioning, async queue, storage:**
  [[fal-platform-engagement]].
- **For style/material/lighting vocabulary that models reliably understand:**
  [[ai-art-style-vocabulary]].
- **After any asset:** [[creative-quality-gate]] six-dimension scoring.
- **For directorial method and current practitioner techniques:**
  [[filmmaking-knowledge-graph]] and its practitioner nodes.
- **Deployable by:** the Filmmaking Avatar and the Creative Director Avatar.

---

*Established 2026-07-03 from the theforest.digital beta film. This is a living skill —
every subsequent production adds its failures-and-fixes here. Governance: Board-level
warehouse standard (see boards/SKILL_NOTIFICATION_AI_FILMMAKING.md).*
