---
name: fal-platform-engagement
description: "How to engage with the fal.ai platform optimally, not just individual models — reference-image conditioning, custom LoRA training, async queue/webhook architecture, and storage/privacy considerations. Built 2026-07-02 after a session spent fighting text-prompt-only generation for problems the platform already has dedicated tools for (continuity, character consistency, structural precision)."
license: Genesis Holdings internal
---

# fal.ai Platform Engagement

## Why this exists

An entire session was spent trying to solve continuity, character consistency, and
structural precision problems using text prompts alone against single-shot model
calls — when fal.ai, as a platform, has three dedicated capabilities that directly
solve exactly those problems: reference-image conditioning, custom LoRA training, and
proper async job handling. This skill exists so the platform gets engaged as a
platform, not as "one model, one prompt, one image," from the start of the next
project.

---

## PART 1 — The core question this was built to answer: upload everything, or a subset?

**Short answer: neither literally "all assets" nor a single reference — curated,
task-relevant subsets, layered on top of a trained style LoRA.**

Reasoning:
- **More reference images is not strictly better.** Reference conditioning works by
  the model attending to what's relevant in the reference set; feeding in irrelevant
  material dilutes the signal rather than reinforcing it. The right number is "as many
  as are actually relevant to this specific generation," not "as many as we have."
- **Style consistency and content/composition guidance are two different jobs, and the
  platform has a different tool for each:**
  - For **style consistency across everything** (the exact problem that caused every
    F1-CONTINUITY failure this session): train a **custom LoRA** once on the full set
    of approved canon assets. This bakes the style in at the model level — every
    subsequent generation starts from the correct visual fingerprint instead of
    fighting toward it with prose. See Part 2.
  - For **specific compositional or character guidance on a single generation**
    (e.g., "match this character's face" or "use this exact color grade"): use a
    model with **multi-reference conditioning** and feed in 2-4 curated, directly
    relevant images for that specific job. See Part 3.
- **Combine both where possible:** LoRA for baseline style DNA, targeted 2-4 image
  references for the specific compositional ask on top of that. This wasn't tested
  this session — flagged as the first thing to try next time, not assumed to work.

---

## PART 2 — Custom LoRA training (the highest-leverage capability not used this session)

fal.ai lets you train a custom LoRA (a lightweight fine-tune) directly on your own
image set, in minutes, for a few dollars — this is the actual fix for the continuity
problem this whole session fought with prompts alone.

**Models:** `fal-ai/flux-lora-fast-training` (Flux.1), `fal-ai/flux-2-trainer`
(Flux.2, newer). Cost: ~$2 per training run, scales with training steps. Turnaround:
roughly 15-30 minutes to train, generation-ready immediately after.

**Two training modes:**
- **Style training** — train on a consistent set of images sharing a visual style
  (exactly our situation: the ~10 approved theofrest canon stills). Set `is_style:
  true`, which disables auto-captioning/segmentation since the point is the aesthetic,
  not any single subject.
- **Character training** — train on a specific recurring character/subject for
  consistency across scenes (relevant to the Planter problem, if a properly
  human-realistic Planter reference set is ever assembled).

**Recommended action for this project:** train a "theofrest-style" LoRA now, using
the confirmed-good canon assets (Rings, Grove, Canopy, Moss, the de-faced Mycelium
edits, Seed) as the training set. Every future generation should be run through this
LoRA rather than starting from a bare base model and a paragraph of style description.
This is infrastructure — train once, reuse indefinitely, and it should make the
F1-CONTINUITY failure that hit almost every asset this session structurally much less
likely.

---

## PART 3 — Multi-reference conditioning (for per-generation guidance)

Several models accept multiple reference images directly in the same call, and use
them to guide character/style/object consistency without any training step:

| Model | Reference capacity | Notes |
|---|---|---|
| **FLUX.2 [pro]** | Up to 8 references via API (10 in playground) | Modifies backgrounds/lighting/style across edits while preserving identity — no fine-tuning needed |
| **FLUX.1 Kontext [pro]** | Reference-based, no fine-tuning | Already in use this session for sequential single-purpose edits — robust across successive edits with minimal drift |
| **Nano Banana Pro** | Up to 14 images | Strongest raw reference capacity in the current roster; also reasons about spatial relationships before rendering (see `creative-quality-gate` roster table) |

**Practical rule:** when a generation needs to match something specific (a character's
face, an established color grade, a prior beat's composition), reach for one of these
models and attach 2-4 directly relevant reference images, rather than describing the
target in prose and hoping. This is a different tool from Part 2's LoRA — reach for
this when the need is per-generation and specific, reach for the LoRA when the need is
"everything should share this visual DNA."

---

## PART 4 — Async queue and webhooks (for anything beyond a quick still)

fal's documented recommended pattern for production use is **async**, not the
synchronous `fal.run` calls used throughout this session (which are fine for quick
stills but risk timing out or blocking unnecessarily on longer jobs):

1. **Submit** a request to the queue (`queue.fal.run/{model}/submit`) — returns a
   `request_id` immediately.
2. **Either poll** the queue status endpoint for completion, **or register a
   webhook** URL to be notified when the job finishes — recommended specifically for
   long-running jobs (video generation, LoRA training) rather than holding a
   connection open.
3. **Webhook handling must be idempotent** — fal retries failed deliveries up to 10
   times over 2 hours, so a webhook handler needs to tolerate repeat deliveries for
   the same `request_id` without double-processing.

**When this matters for this project:** every image generation this session was a
quick synchronous call and that was fine. The moment this moves to actual **beat-length
video generation** (Kling, Veo, Sora, Wan — anything producing several seconds of
video, not a still), switch to the async submit/poll or submit/webhook pattern. A
video job can run long enough that a blocking synchronous call becomes the wrong tool.

---

## PART 5 — Storage and privacy, worth knowing before uploading anything sensitive

Files uploaded to fal's storage (via `fal.storage.upload()`, base64 data URI, or
generated outputs) are returned as URLs on fal's CDN (`v3b.fal.media/files/...`).
These URLs appear to be **accessible to anyone who has the link, not authenticated to
your account** — security through an unguessable path, not real access control.
**Before uploading unreleased brand IP, concept art, or anything sensitive as a
reference image, be aware it will sit on a link-accessible public URL**, not a private
authenticated store. For this project's current assets (early-stage concept art, not
yet public) this is a real, if modest, consideration — worth an explicit decision
rather than an assumption, especially before uploading anything more sensitive
(unreleased product designs, unfiled IP, etc.) later in the portfolio's use of this
platform.

---

## PART 6 — Summary recommendation for this project specifically

1. **Train the theofrest-style LoRA now** on the ~10 approved canon stills. This is
   the single highest-leverage action available and directly addresses the
   continuity failure that hit almost everything generated this session.
2. **Use FLUX.2/Kontext/Nano-Banana-Pro multi-reference input** for any generation
   that needs to match something specific — 2-4 curated references, not the whole
   asset library indiscriminately.
3. **Switch to async queue/webhook handling** the moment video generation (not
   stills) starts.
4. **Flag the storage/privacy consideration explicitly** to the Guardian before
   uploading anything more sensitive than early-stage concept art as a reference.
5. **None of this replaces the Creative Quality Gate.** Better tooling reduces the
   failure rate; it doesn't replace scoring the output against the brief before
   calling it done.

---

**Related:** `creative-quality-gate/SKILL.md` (model roster, Section 2a) ·
`ai-art-style-vocabulary/SKILL.md`

**Sources consulted:**
- [Train FLUX LoRA Fast](https://fal.ai/models/fal-ai/flux-lora-fast-training) · [FLUX.2 Trainer](https://fal.ai/models/fal-ai/flux-2-trainer)
- [fal File Storage docs](https://fal.ai/docs/documentation/development/file-storage)
- [fal Asynchronous Inference docs](https://docs.fal.ai/model-apis/model-endpoints/queue) · [fal Webhooks docs](https://docs.fal.ai/model-apis/model-endpoints/webhooks)
- [Best AI Models for Character Consistency](https://queststudio.io/blog/best-ai-models-for-character-consistency) · [fal Best Image Models](https://fal.ai/explore/best-image-models)
