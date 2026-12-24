# SOUND DESIGN — the deep skill
## Genesis Holdings AI Filmmaking | The single biggest quality differentiator
### Established 2026-07-03 | Companion to [[ai-filmmaking]]

---

## WHY SOUND IS THE MOAT

Most AI film is **visually** competitive and **sonically** thin — a voiceover, one
music track, maybe a whoosh. Audiences don't consciously notice great sound, but they
*feel* its absence: without it, even beautiful footage reads as a slideshow. **Sound is
where 80% of the emotion lives and where 90% of AI films fail.** Getting it right is the
cheapest, highest-impact way FOREST's films read as *cinema* rather than *AI content*.

The theforest beta film v3 is a case in point: it has VO + one music track + a rings
duck — competent, but the visuals are carrying it alone. This skill exists to close
that gap on every future film.

**Governing principle:** design sound in *layers*, and — crucially — generate the
sync'd layers (foley, ambience, SFX) **from the finished footage itself**, so the audio
matches the picture frame-for-frame. This is the technique AI filmmakers overlook.

---

## THE SIX LAYERS OF FILM SOUND

Every film's audio is built from these, mixed together. Design each deliberately.

| Layer | What it is | Emotional job |
|---|---|---|
| **1. Dialogue / VO** | Spoken word — the narration spine | Meaning, guidance, intimacy |
| **2. Foley** | Movement sounds synced to action — footsteps, cloth, handling, a seed settling | Physical believability, presence |
| **3. Ambience / room tone** | The continuous bed of a place — forest wind, birds, distant hum | Establishes world; its *absence* is felt as wrongness |
| **4. SFX (designed)** | Non-diegetic/hero sounds — the ignition pulse, the "seal," a magical shimmer | Punctuation, magic, impact |
| **5. Music / score** | The emotional throughline | Directs how the audience feels, moment to moment |
| **6. Silence** | Deliberate absence | The most underused tool — a beat of silence before a swell hits harder than any sound |

---

## THE AI SOUND TOOLKIT (fal model IDs, confirmed 2026-07-03)

### Video-to-audio (the key layer most AI film skips — synced foley/ambience/SFX)
These analyse the **finished video** and generate audio synchronized to the picture
frame-for-frame. This is how you get foley/ambience that actually matches AI footage.

| Model | fal ID | Use |
|---|---|---|
| Hunyuan Video Foley | `fal-ai/hunyuan-video-foley` | Foley/SFX for a video clip |
| ControlFoley | `fal-ai/controlfoley` | Text-shaped foley, timing-matched to on-screen action |
| Mirelo SFX 1.6 | `mirelo-ai/sfx1.6/video-to-video` | Synced sound bed, up to 60s, returns video+track |
| Mirelo SFX v1 | `mirelo-ai/sfx-v1/video-to-audio` | Returns just the synced audio track |

### Designed sound effects (hero SFX, from text)
- **ElevenLabs SFX** — current quality leader; 48kHz/24-bit broadcast-ready, up to 30s,
  rated indistinguishable from recorded foley in blind tests, royalty-free commercial.
  (Confirm current fal endpoint, e.g. `fal-ai/elevenlabs/sound-effects`, or via
  ElevenLabs API. Use for designed hero sounds: the ignition, the seal, the shimmer.)

### Music / score
- `fal-ai/elevenlabs/music` — high-quality music, fine controls
- `sonilo/v1.1/text-to-music` — production-ready music, control over style/mood/
  instrumentation/**exact duration** (useful for scoring to a locked runtime)

### Dialogue / VO
- `fal-ai/elevenlabs/text-to-dialogue/eleven-v3` — realistic dialogue/VO
- (This project used ElevenLabs "Piper" voice for the theforest VO)

### Timing / spotting
- `fal-ai/elevenlabs/speech-to-text` — word/segment timestamps (the VO-timing extraction
  that anchors the whole edit — see [[ai-filmmaking]] Phase 1)

### One-pass full soundtrack (fast option)
- Foley-Omni-class models generate speech+SFX+music synced from video in one pass —
  fast for drafts, but **layered control beats one-pass for premium work.** Use one-pass
  for speed, layered for the hero film.

---

## THE SOUND WORKFLOW (layered, premium)

Run *after* picture lock (the visual cut is done), so sync'd layers match the final
footage:

1. **Spot the film** — watch the locked cut and mark, per beat, what each of the six
   layers needs (this is "spotting," the sound designer's first job).
2. **VO** — already the spine (locked in [[ai-filmmaking]] Phase 1). Sits on top,
   forward in the mix.
3. **Ambience bed** — lay a continuous environmental bed per location (forest wind +
   birds for theforest). Generate via video-to-audio, or a looped ambience track. This
   is the layer whose *absence* makes footage feel dead — never skip it.
4. **Foley** — run the footage through a video-to-audio foley model
   (`hunyuan-video-foley` / `controlfoley` / Mirelo) to get movement-synced sound
   (the seed settling, leaves rustling, rain landing). Frame-accurate because it's
   generated *from the picture*.
5. **Designed SFX (hero sounds)** — generate the punctuation moments as discrete
   ElevenLabs SFX and place them by hand on the beat (ignition pulse at network-light-up,
   a soft chime + shimmer as the seed relights, a low "seal" on the ring). These are the
   moments the audience remembers.
6. **Music/score** — one continuous cue mapped to the emotional arc, swelling at the
   Peak-End moment (not necessarily the visual climax). Duck under VO and under gravity
   beats. Generate to exact runtime (`sonilo` supports exact duration).
7. **Mix** — balance the six layers: VO forward and always intelligible; music ducked
   under VO (and further under gravity beats); ambience low and constant; foley subtle;
   hero SFX punchy but not comic. Use EQ/compression/reverb to seat everything in one
   space. Leave room for **silence** before big moments.

---

## SOUND FOR THE theforest FILM (specific upgrade path from v3)

v3 currently has: VO + one music track + rings duck. The premium upgrade:
- **Ambience:** a soft night/dusk forest bed (wind through the giant trees, distant
  birds, faint magical shimmer) under the whole film — dropping out to near-silence at
  the seed's darkest "fading" moment, returning warm when the rain relights it.
- **Foley:** run each beat clip through a video-to-audio foley pass — the seed husk
  creak, the rain droplets landing (each a soft golden *plink*), roots spreading,
  leaves.
- **Hero SFX:** ignition pulse when the mycelium network lights up; a rising shimmer +
  soft chime as the seed relights under the rain; a low resonant "seal" on the ring
  forming; a warm bloom as the tree fruits.
- **Silence:** a held beat of near-silence right before the rain arrives — so the first
  golden droplet *lands* with weight.
- **Score:** re-score as one continuous cue that dips to near-nothing at the seed's
  fade and swells as it revives (the Peak-End moment), rather than a uniform bed.

---

## INTEGRATION
- Runs as an extension of [[ai-filmmaking]] Phase 6 (Assembly) — specifically a
  **sound pass after picture lock.**
- Scored on the film-extended [[creative-quality-gate]] (audio-sync dimension).
- Model IDs live in [[fal-platform-engagement]] roster (audio section).
- A **signature sound palette** (the theforest ignition/seal/shimmer sounds) is a
  claimable brand asset — register it in the [[theforest-ip-asset-registry]].

---

**Related:** [[ai-filmmaking]] · [[filmmaking-knowledge-graph]] · [[creative-quality-gate]] ·
[[fal-platform-engagement]] · [[theforest-ip-asset-registry]]

**Sources (2026-07-03):** StudioBinder / No Film School sound-design fundamentals;
Curious Refuge & PixVerse AI-SFX comparisons; ElevenLabs SFX docs; MMAudio / Mirelo /
Hunyuan Foley / ControlFoley (fal catalog); Foley-Omni.
