# SHOT LIBRARY & REUSABLE ASSET SYSTEM
## Genesis Holdings AI Filmmaking | So films compound instead of restarting
### Established 2026-07-03 | Companion to [[ai-filmmaking]]

---

## WHY

Every film this far started assets from scratch. That's waste and it's a continuity
risk. Milimo Video's "reusable story elements" (characters, locations, objects with
trigger-word injection) shows the better way: **save every approved asset as a
versioned, reusable element**, so each production builds on a growing library rather
than a blank page. Assets compound; quality and speed rise every film.

## WHAT GETS LIBRARISED

Per brand/universe, maintain a persistent, versioned library of:

| Element type | What's stored | Reuse |
|---|---|---|
| **Characters** | Canonical reference image + written identifier list + best variants | Drop into new scenes via reference-lock (Nano Banana / Kontext) |
| **Style LoRAs** | Trained LoRA file + trigger word + training-set manifest | Apply to all new stills for instant on-brand style |
| **Locations / worlds** | Master establishing frames (e.g. the magical-forest master) | Crop for close-ups, re-light for new beats |
| **Signature motifs** | Root-network, glowing raindrops, ring-glow, etc. | Composite / reference into new shots |
| **Sound signatures** | Ignition pulse, seal, shimmer, theme, ambience bed | Place directly; keeps sonic branding consistent |
| **Beat clips** | Every rendered motion clip, tagged by beat/meaning | Re-cut into new edits, social clips, teasers |
| **Palette + prompts** | Locked hex values, the working style-prefix, validated prompts | Paste into new generations |

## STRUCTURE (per brand)

```
brands/<brand>/film-library/
├── LIBRARY-INDEX.md          ← master manifest, versioned
├── characters/               ← ref image + identifier list per character
├── loras/                    ← trained LoRA files + trigger words + manifests
├── worlds/                   ← master establishing frames
├── motifs/                   ← signature texture/motif assets
├── sound/                    ← signature SFX, theme, ambience
├── clips/                    ← rendered beat clips, tagged
└── prompts/                  ← validated prompts, palette, style-prefix
```

For theforest, the founding library is the `US FOREST/` + `v4-fal-renders/` assets and
the `theoforest_style` LoRA — this session's output *is* the seed library.

## RULES

1. **Every approved asset enters the library** (and, for theforest, the
   [[theforest-ip-asset-registry]] for the mint) before the production closes.
2. **Version everything** — v1/v2/v3 kept; the current canonical clearly marked.
3. **Reference-lock from the library** rather than regenerating characters from prose.
4. **The library is checked first** at the start of every production — reuse before
   regenerate.

**Related:** [[ai-filmmaking]] · [[fal-platform-engagement]] · [[theforest-ip-asset-registry]] ·
[[shot-library]] feeds and is fed by the [[filmmaking-knowledge-graph]].
