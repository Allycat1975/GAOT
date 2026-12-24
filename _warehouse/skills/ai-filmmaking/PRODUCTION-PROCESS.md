# AI FILMMAKING — PRODUCTION PROCESS RUNBOOK
## The per-production operational checklist (companion to the [[ai-filmmaking]] SKILL)

Run top to bottom for any film. The SKILL explains *why*; this is the *do*. Tick every
box; skipped boxes are where the failures happened.

---

### PHASE 0 — CONCEPT & CANON  ☐
- ☐ Ontology/concept metaphor written down
- ☐ Palette locked (named hex values)
- ☐ Character bible: reference image + written identifier list per character
- ☐ Voice/register defined
- ☐ Runs through [[creative-quality-gate]] pre-gen routing gate

### PHASE 1 — VOICEOVER SPINE  ☐
- ☐ Final VO recorded/generated
- ☐ Per-line timing extracted (STT with word/segment timestamps)
- ☐ Total runtime confirmed (the film's target length)

### PHASE 2 — BEAT MAP  ☐
- ☐ One row per VO line: `[start–end] | text | shot | REQUIRED MOTION`
- ☐ Each beat's motion named and tied to its line (no "idle")
- ☐ Each beat typed: character / infrastructure / establishing-transition
- ☐ Gaps identified (assets that don't exist yet)

### PHASE 3 — STYLE LOCK  ☐
- ☐ Canon stills gathered (all face/continuity-verified)
- ☐ LoRA trained (`fal-ai/flux-lora-fast-training`, is_style:true) — VERIFY real result
- ☐ Trigger word recorded

### PHASE 4 — STILLS  ☐  (per beat)
- ☐ Model chosen per beat (name the alternative you rejected — gate rule 2a)
- ☐ Character beats driven by reference image (not prose)
- ☐ Prompt shown before spend
- ☐ Each still verified against character bible (count identifiers)
- ☐ Each still scored on [[creative-quality-gate]]

### PHASE 5 — MOTION  ☐  (per beat)
- ☐ Start/end frames prepared where motion must be specific (fades, transforms, reveals)
- ☐ Motion prompt written to the VO line (not generic)
- ☐ Camera locked where subject is the story; camera move where reveal is the story
- ☐ Prompt shown before spend
- ☐ Each clip verified by extracting start/mid/end frames (never trust "completed")
- ☐ Full frame count checked (no silent truncation)

### PHASE 6 — ASSEMBLY  ☐
- ☐ Clips cut to beat-map windows against VO spine
- ☐ Transitions: hard cut / ~1–1.2s dissolve (started mid-motion) / match-on-action
- ☐ NO freeze-padding to fill time
- ☐ Audio: VO forward, music ducked, ducked further on gravity beats
- ☐ Export to VO total length; verify duration + size

### PHASE 7 — QC GATE + DELIVER  ☐
- ☐ Every asset scored on all six [[creative-quality-gate]] dimensions
- ☐ Fixes are targeted regen (named defect → named change), never blind
- ☐ Wrong-medium assets killed (deleted), not edited forward
- ☐ Guardian cold-review before "final"

---

## STANDING DISCIPLINES (every phase)
- **Show the prompt before spending.**
- **Verify the actual output; never trust a "completed" status.**
- **Check the model roster; don't default to the last tool that worked.**
- **Continuity is checked against canon, not assumed.**

*Companion to [[ai-filmmaking]], [[creative-quality-gate]], [[fal-platform-engagement]],
[[ai-art-style-vocabulary]], [[filmmaking-knowledge-graph]].*
