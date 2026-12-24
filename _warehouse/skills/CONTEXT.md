# SKILLS — CONTEXT
## Genesis Holdings | Warehouse — Claude Skills
### Layer 3: Subfolder Context | JvC Compliant

---

## PURPOSE

This folder holds every Claude Code skill warehoused for Genesis-wide use — one folder per skill,
each containing at minimum a `SKILL.md` and often supporting templates, references, or scripts.
Skills are invoked directly (`Skill` tool / slash command) by any avatar or session that needs
that capability; per root CLAUDE.md Rule 2, a skill not warehoused here does not officially exist
at the holding level.

**This pass does not go inside individual skill folders** (that is a separate, later documentation
pass per the task brief) — this file only indexes what exists at the `skills/` level.

**Load first:** `resources/awesomeskill-library.md` (one level up) before building a *new* skill —
check the public marketplace first per its stated protocol.

---

## WHAT'S HERE (verified 2026-09-04) — 31 skill folders

| Skill | Purpose (from folder contents) |
|---|---|
| `ai-art-style-vocabulary` | Shared vocabulary for AI art style prompting |
| `ai-filmmaking` | Full production pipeline — process, shot library, sound design, awards-submission track, FOREST IP asset registry |
| `auto-research` | Literature/citation gap research |
| `brand-strategist` | Brand strategy support |
| `business-interview` | Structured interview templates for business discovery |
| `context-engineering` | Prompt/context design |
| `conversation-harvester` | Converts session transcripts into knowledge graph nodes — see `metadata.json` |
| `conversion-copywriter` | Conversion-focused copywriting |
| `creative-director` | Design process guidance |
| `creative-psychologist` | Psychology-grounded creative critique |
| `creative-quality-gate` | QC gate for creative/AI-generated output before ship (referenced as Process #5 in `processes/PROCESS_INDEX.md`) |
| `documentation-and-adrs` | Documentation / architecture decision records |
| `fal-platform-engagement` | fal.ai platform usage |
| `git-workflow-and-versioning` | Git workflow standards |
| `inventor-interview` | Full + initial inventor interview scripts |
| `ip-drafter` | IP drafting templates |
| `last30days` | Recent-activity summarisation |
| `legacy-data-graph` | Extracts Excel/Word/PDF/CSV content into a knowledge graph (`extract.py`, `query.py`) |
| `logo-designer` | Logo design |
| `media-knowledge-graph` | YouTube/bookmark/URL content into a knowledge graph (`ingest.py`, `query.py`, `reason.py`) |
| `motion-designer` | Motion design |
| `paperclip-task-manager` | **Primary Paperclip interface skill** — includes `scripts/beads_log.ps1` |
| `peer-review-board` | PRB quality gate for academic papers — includes `METHOD_CORPUS.md` |
| `planning-and-task-breakdown` | Task planning |
| `premium-web-design` | High-end web design, with a `research/` subfolder |
| `security-and-hardening` | Security hardening guidance |
| `signature-web` | Signature web build patterns — `references/` + `scripts/` |
| `spec-driven-development` | Spec-first development workflow |
| `typst-forest-documenter` | **Markdown → museum-grade PDF in the theforest.digital visual DNA** — warm parchment `#F3EEE3`, sumi-e ink `#22201B`, vermilion accent `#CF4A2C`. Includes `forest.typ` template + `build_forest_pdf.py`. Uses Typst (not a PDF library) because it lays tables out natively |
| `trusti-attribution` | Restored recovered skill for TRUSTI Allocation Formula, Novelty Coefficient estimation, contribution matrices, PRA routing, and attribution fairness |
| `ux-psychology` | UX psychology principles (distinct from the `research/ux-psychology/` folder one level up in `_warehouse/`, which is the underlying research corpus this skill likely draws on) |
| `watch` | Watch/analyse video content |

---

## ROUTING TABLE

| Task | Skill | Notes |
|---|---|---|
| Paperclip interface instructions | `paperclip-task-manager/SKILL.md` | Per root CLAUDE.md routing table |
| Add a session to the knowledge graph | `conversation-harvester/SKILL.md` (+ `tools/conversation_graph/harvest.ps1`) | Per root CLAUDE.md routing table |
| Peer review a paper | `peer-review-board/SKILL.md` | Per root CLAUDE.md routing table; see `_peer_review/CONTEXT.md` first |
| Legacy-data or media knowledge graph build | `legacy-data-graph/` or `media-knowledge-graph/` | Different sources (files vs. video/bookmarks), same graph pattern |
| Brand/creative work | `brand-strategist/`, `creative-director/`, `creative-psychologist/`, `creative-quality-gate/` | Chain: strategy → direction → psychology critique → quality gate |
| Filmmaking / theforest video work | `ai-filmmaking/` | Includes IP asset registry specific to theforest |
| **Any Markdown → presentable PDF** | `typst-forest-documenter/SKILL.md` | The Forest house style. Supersedes `_warehouse/tools/pdf/make_genesis_pdf.py` (IP ACCESS navy/teal, hand-rolled table layout, since found to clip cells) |
| IP attribution, token allocation, Novelty Coefficient, PRA fairness | `trusti-attribution/SKILL.md` | Restored from `_genesis_dev` during FINAL_ROLLOUT mapping; include NC angle in Tim-facing outreach only after claim/path/outreach gates clear |

---
*CONTEXT.md | `_warehouse/skills/` | Written 2026-07-29 | Updated 2026-09-04 to restore `trusti-attribution` from recovered IP ACCESS/Pheromind build evidence.*
