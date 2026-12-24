---
name: typst-forest-documenter
type: skill
tier: 1
domain: design / document production
owner: creative_director_brand_strategy
warehouse: _warehouse/skills/typst-forest-documenter/
version: 1.0
created: 2026-08-13
status: ACTIVE — Guardian sign-off pending (Rule 3 / J.7)
---

# SKILL — Typst Forest Documenter

Turns any Genesis Markdown document into a museum-grade PDF carrying the
**theforest.digital visual DNA**: minimalist Japanese design principles, warm parchment,
sumi-e ink typography, a single vermilion accent.

The output should read as *calm, authoritative and beautiful* — suitable for whitepapers,
board papers, executive briefs and anything a partner or regulator will see.

---

## 1. VISUAL DNA

| Role | Colour | Use |
|---|---|---|
| Paper / ground | `#F3EEE3` warm parchment | Every page fill. Never white |
| Ink / body | `#22201B` sumi-e black | Body copy, headings |
| Accent / seal | `#CF4A2C` vermilion | Sparingly: heading separators, rules, list markers, the seal |
| Hairline | `#C9C2B4` | Table rules, footer rule |
| Muted | `#8A857A` | Metadata, folios, draughting marks |

**Typography.** Body serif at 11pt, 0.65em leading, justified (Libertinus Serif —
Nimbus Roman is the specified face but is not present on Windows).

**Headings are Poppins, flush left, with a short vermilion rule beneath** —
`20pt − level × 2pt`, bold. This follows the **Civilisation Principle whitepaper**
(`aria_civ/P-CIV-W_CIVILISATION_PRINCIPLE_WHITEPAPER_v4.pdf`), which is the reference
document for the house style: it sets Poppins throughout and puts every heading flush
left over a short accent underline. That is deliberately **not** the centred
`· heading ·` form in the source skill text — a centred heading over flush-left body
copy breaks the column the reader's eye is following. Same structure as CIV, in vermilion
rather than teal.

Poppins is loaded from `aria_civ/fonts/` via the compiler's `font_paths`.

**Composition.** Generous negative space. The accent is a seasoning, never a theme — one
vermilion mark should carry a whole page. Faint registration ticks and a small drawn seal
echo the draughting marks in the e-sumi plates.

---

## 2. WHY TYPST AND NOT A PDF LIBRARY

The first attempt at this hand-rolled PDF output with `fpdf2`, measuring table row heights
manually. It produced clipped cells, text spilling past row boundaries, justified table
cells with rivers of white space, and words broken mid-token. **Tables are the reason this
skill uses Typst:** Typst lays them out natively, so height measurement, wrapping, page
breaking and column sizing are the engine's problem, not ours.

The superseded renderer is at `_warehouse/tools/pdf/make_genesis_pdf.py`. It still produces
the earlier IP ACCESS navy/teal house style; use this skill instead for anything Forest.

---

## 3. USE

```bash
cd _warehouse/skills/typst-forest-documenter

# one document
python build_forest_pdf.py path/to/DOC.md --outdir path/to/pdf --label "Collection Name"

# a whole folder (glob is relative to genesis_holdings/)
python build_forest_pdf.py --glob "banking/*.md" --outdir ../../../banking/pdf \
    --label "Banking Sector Study" --collection "Genesis Holdings"
```

| Flag | Meaning |
|---|---|
| `--outdir` | Where the PDFs land. Required |
| `--label` | Footer label, left of the folio |
| `--collection` | Small tracked caps line at the top of the cover |
| `--glob` | Repeatable; resolved relative to the holding root |

**Pipeline:** `.md` → pandoc (`-t typst`) → body fragment → `forest.typ` shell → `typst.compile` → PDF.

**Dependencies:** `pandoc` (3.x) and the `typst` Python binding (`pip install --user typst`).
Both are present on the Guardian workstation as of 13/08/2026.

---

## 4. WHAT THE TEMPLATE HANDLES

Headings H1–H4, paragraphs, bullets and nested bullets, numbered lists, task checkboxes,
blockquotes, fenced code, inline `code`, links, horizontal rules, and tables of any shape.

Three non-obvious behaviours worth knowing:

1. **Front matter moves to the cover.** An H1 followed by H2/H3 metadata lines and a `---`
   is lifted out of the body and set as title / subtitle / metadata. It is not repeated.
2. **Table cells are forced left-aligned.** Pandoc centres every column by default, which
   is hard to scan and reads as amateur typesetting.
3. **Long code spans get zero-width break opportunities** after `/`, `_`, `.` and `-`, so
   file paths wrap inside narrow table cells. **Never after a backslash** — inside a table
   cell a backslash is escaping the next character, and a break voids the escape.

---

## 5. THE E-SUMI PLATES

Five plates, supplied 13/08/2026, live in `plates/`. Ink-wash on washi ground, one
vermilion accent, faint draughting marks, a red seal, vertical kanji.

### Run `prepare_plates.py` before first use

```bash
python prepare_plates.py     # writes plates/_prepared/, never touches the originals
```

Dropping the artwork straight onto the page does not work, for two reasons the eye catches
immediately:

- **The grounds differ.** The plates sit on paper around `#E5DECF`; the page is `#F3EEE3`.
  Small, but it reads as a pasted-on rectangle — you see the edge of the image, not the
  artwork. The prepare step applies a per-image linear lift (`out = in × target/source`)
  which fixes black at black, so the sumi ink stays exactly as dark and only the ground moves.
- **The top and left edges still show** even once colours match, because of the plates' own
  paper texture and vignette. Those two edges are feathered into the page colour over the
  outer sixth. The bottom and right edges need no treatment — they bleed off the page.

It also drops each plate from ~2MB to ~150KB. Finished PDFs are 230–610KB.

### Placement and mapping

The plate **bleeds off the bottom-right page corner** — the compositional habit of the
originals, subject floated in a wide empty field and cropped by the frame.

`PLATE_THEMES` maps document subject to plate by a keyword in the filename, so the image
*means* something rather than decorating:

| Motif | Keyword | Goes on |
|---|---|---|
| Seed splitting beneath a droplet — 第一個信念 | `seed` | Foundational documents, charters, first principles |
| Interlaced knot — 結緣 | `knot` | Protocol, network, partnership |
| Persimmon branch — 可見之收穫 | `fruiting` | Outcomes, results, revenue, markets |
| Dark rock on raked ground | `soil` | Regulation, compliance, infrastructure |
| Bamboo shoot from the husk — 節生 | `rain` | Plans, roadmaps, build programmes |

Unmatched documents get a stable plate by hash, so a given file always renders the same.

> **Never substitute the cinematic FOREST film art** in `forest_launch/media_raw/`. It is a
> legitimate part of the brand world — warm, photoreal, made for the film — but a different
> visual language. It put a smiling cartoon cloud on the cover of a banking sector study.

---

## 6. APPLIED TO DATE

| Collection | Count | Output |
|---|---|---|
| Banking Sector Study | 16 | `banking/pdf/` |
| First Principles Board deep dives | 15 | `boards/first_principles_2026-08-08/pdf/` |
| My Daily Bread | 1 | `my_daily_bread/pdf/` |

32 documents, 333 pages, 13/08/2026. Every cover carries a plate; PDFs are 230–610KB.

---

## 7. STANDARD

Before a document ships, look at the rendered pages — do not trust that it compiled.
Rasterise and inspect:

```python
import fitz
fitz.open("out.pdf")[3].get_pixmap(dpi=100).save("check.png")
```

The bar is the one in the source skill: *"museum-grade standard of calm and authority."*
A document that compiles but has a clipped table has failed.

---

*Warehouse skill | v1.0 | 13/08/2026 | Requires Guardian sign-off per Rule 3 / J.7*
