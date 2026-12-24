// ═══════════════════════════════════════════════════════════════════════════
// FOREST DOCUMENTER — theforest.digital visual DNA
// Museum-grade Typst template for Genesis Holdings documents.
//
//   Paper / ground   warm parchment   #F3EEE3
//   Ink / body       sumi-e black     #22201B
//   Accent / seal    vermilion        #CF4A2C
//
// Minimalist Japanese design principles: generous negative space, a single
// accent colour used sparingly, faint draughting marks, and a vermilion seal.
// ═══════════════════════════════════════════════════════════════════════════

#let forest-paper     = rgb("#F3EEE3")
#let forest-ink       = rgb("#22201B")
#let forest-vermilion = rgb("#CF4A2C")
#let forest-mute      = rgb("#8A857A")   // faint draughting / metadata
#let forest-hair      = rgb("#C9C2B4")   // hairline rules
#let forest-wash      = rgb("#EAE4D6")   // table header wash

// Headings are Poppins — the face used throughout the Civilisation Principle
// whitepaper (`aria_civ/P-CIV-W_..._v4.pdf`), which is the reference document for
// this house style. Loaded from aria_civ/fonts/ via the compiler's font_paths.
#let forest-serif = ("Nimbus Roman", "Libertinus Serif", "Constantia", "Georgia", "Times New Roman")
#let forest-sans  = ("Poppins", "Nimbus Sans", "Inter", "Segoe UI", "Helvetica", "Arial")
#let forest-mono  = ("Consolas", "DejaVu Sans Mono", "Courier New")

// ── The vermilion seal ─────────────────────────────────────────────────────
// A drawn chop rather than a glyph, so it can never fail to a missing font.
#let forest-seal(size: 9mm) = {
  box(width: size, height: size)[
    #place(top + left, rect(
      width: size, height: size,
      stroke: 0.8pt + forest-vermilion,
      radius: 0.4pt,
    ))
    #place(top + left, dx: size * 0.18, dy: size * 0.18, rect(
      width: size * 0.28, height: size * 0.28,
      stroke: 0.55pt + forest-vermilion,
    ))
    #place(top + left, dx: size * 0.54, dy: size * 0.18, rect(
      width: size * 0.28, height: size * 0.28,
      stroke: 0.55pt + forest-vermilion,
    ))
    #place(top + left, dx: size * 0.18, dy: size * 0.54, rect(
      width: size * 0.28, height: size * 0.28,
      stroke: 0.55pt + forest-vermilion,
    ))
    #place(top + left, dx: size * 0.54, dy: size * 0.54, rect(
      width: size * 0.28, height: size * 0.28,
      stroke: 0.55pt + forest-vermilion,
    ))
  ]
}

// ── Faint registration marks, as in the e-sumi plates ──────────────────────
#let forest-ticks(len: 14mm) = {
  box[
    #place(top + left, line(length: len, stroke: 0.3pt + forest-hair))
    #place(top + left, dy: 1.6mm, line(length: len * 0.45, stroke: 0.3pt + forest-hair))
    #place(top + left, dy: 3.2mm, line(length: len * 0.7, stroke: 0.3pt + forest-hair))
  ]
}

// ── Cover ──────────────────────────────────────────────────────────────────
#let forest-cover(
  title: "",
  subtitle: none,
  meta: (),
  collection: "Genesis Holdings",
  plate: none,          // path to an e-sumi plate
  code: none,           // small monospace identifier, as on the plates
) = {
  page(
    margin: (top: 34mm, bottom: 26mm, left: 26mm, right: 26mm),
    header: none,
    footer: none,
  )[
    // The cover is ragged-right: justification belongs to body copy, not to a
    // display title, where it opens rivers and forces hyphenation.
    #set par(justify: false, leading: 0.62em)
    #set text(font: forest-serif, fill: forest-ink, hyphenate: false)

    #place(top + right, dx: 6mm, dy: -12mm, forest-ticks(len: 20mm))

    #text(font: forest-sans, size: 8.5pt, tracking: 2.4pt, fill: forest-mute)[
      #upper(collection)
    ]

    #v(10mm)

    #block(width: 100%)[
      #text(font: forest-serif, size: 30pt, weight: "bold", fill: forest-ink)[#title]
    ]

    #v(4mm)
    #line(length: 26%, stroke: 1pt + forest-vermilion)
    #v(6mm)

    #if subtitle != none {
      block(width: 88%)[
        #text(font: forest-serif, size: 12.5pt, style: "italic", fill: forest-ink.lighten(18%))[#subtitle]
      ]
      v(4mm)
    }

    #for m in meta {
      block(width: 88%, above: 2.2mm, below: 0mm)[
        #text(font: forest-sans, size: 9pt, fill: forest-mute)[#m]
      ]
    }

    // The plate bleeds off the bottom-right page edge. Two reasons: it is the
    // compositional habit of the e-sumi originals (subject floated in a wide empty
    // field, cropped by the frame), and running it past the trim hides the image
    // boundary — with the ground lifted to the page parchment by prepare_plates.py,
    // the artwork melts into the paper instead of sitting on it as a rectangle.
    #if plate != none {
      place(
        bottom + right,
        dx: 26mm,      // past the right margin, off the page edge
        dy: 26mm,      // past the bottom margin, off the page edge
        image(plate, width: 118mm),
      )
    }

    #place(bottom + left, dy: 4mm)[
      #forest-seal(size: 9mm)
      #v(2.5mm)
      #if code != none {
        text(font: forest-mono, size: 6.5pt, fill: forest-mute)[#code]
      }
    ]
  ]
}

// ── Document shell ─────────────────────────────────────────────────────────
#let forest-doc(
  title: "",
  subtitle: none,
  meta: (),
  collection: "Genesis Holdings",
  plate: none,
  code: none,
  footer-label: "Genesis Holdings",
  body,
) = {
  set document(title: title)

  set page(
    paper: "a4",
    margin: (top: 24mm, bottom: 22mm, left: 25mm, right: 25mm),
    fill: forest-paper,
    footer: context {
      set text(font: forest-sans, size: 7.5pt, fill: forest-mute)
      line(length: 100%, stroke: 0.3pt + forest-hair)
      v(2mm)
      grid(
        columns: (1fr, auto, 1fr),
        align(left)[#footer-label],
        align(center)[#text(fill: forest-vermilion)[·]],
        align(right)[#counter(page).display()],
      )
    },
  )

  set text(font: forest-serif, size: 11pt, fill: forest-ink, lang: "en", region: "gb")
  set par(justify: true, leading: 0.65em, spacing: 1.25em)

  // Headings — Poppins bold, LEFT-aligned, with a short accent rule beneath.
  //
  // This follows the Civilisation Principle whitepaper rather than the centred
  // "· heading ·" form in the source skill: CIV sets every heading flush left with
  // a short teal underline, which holds the eye at the left margin where the body
  // copy starts. Centred headings over ragged-left body text break that column.
  // Same structure here, in vermilion.
  show heading: it => {
    set text(
      font: forest-sans,
      size: 20pt - it.level * 2pt,
      weight: "bold",
      fill: forest-ink,
    )
    set par(justify: false, spacing: 0.8em)
    block(above: if it.level == 1 { 11mm } else { 8mm }, below: 4.5mm)[
      #it.body
      #v(2.2mm)
      #line(
        length: if it.level == 1 { 18% } else if it.level == 2 { 13% } else { 8% },
        stroke: (
          paint: if it.level <= 2 { forest-vermilion } else { forest-hair },
          thickness: if it.level == 1 { 1pt } else { 0.8pt },
        ),
      )
    ]
  }

  // Tables — the reason this template exists. Native Typst layout: no manual
  // height measurement, no overflow, no clipped cells.
  set table(
    inset: (x: 6pt, y: 5.5pt),
    stroke: (x, y) => (
      top: if y == 0 { 0.7pt + forest-ink } else if y == 1 { 0.5pt + forest-ink } else { 0.25pt + forest-hair },
      bottom: 0pt,
      left: 0pt, right: 0pt,
    ),
    fill: (x, y) => if y == 0 { forest-wash } else { none },
  )
  show table: set text(font: forest-sans, size: 8.5pt, fill: forest-ink)
  show table: set par(justify: false, leading: 0.55em)
  show table.cell.where(y: 0): set text(weight: "bold", size: 8.5pt)

  show figure.where(kind: table): set block(breakable: true)
  show figure: set block(breakable: true)

  // Blockquote — vermilion rule, washed ground
  show quote.where(block: true): it => block(
    width: 100%,
    inset: (left: 7mm, right: 5mm, top: 4mm, bottom: 4mm),
    fill: forest-wash.lighten(35%),
    stroke: (left: 1.6pt + forest-vermilion),
  )[
    #set text(style: "italic", size: 10.5pt)
    #set par(justify: true)
    #it.body
  ]

  show raw.where(block: true): it => block(
    width: 100%,
    inset: 5mm,
    fill: forest-wash.lighten(30%),
    stroke: (left: 1pt + forest-hair),
  )[
    #set text(font: forest-mono, size: 8pt, fill: forest-ink.lighten(12%))
    #it
  ]
  show raw.where(block: false): it => text(
    font: forest-mono, size: 9pt, fill: forest-vermilion.darken(12%),
  )[#it]

  show link: it => text(fill: forest-vermilion.darken(18%))[#it]

  set list(marker: (
    text(fill: forest-vermilion)[•],
    text(fill: forest-mute)[–],
    text(fill: forest-mute)[·],
  ), indent: 3mm, spacing: 0.85em)
  set enum(numbering: n => text(fill: forest-vermilion, weight: "bold")[#n.], indent: 3mm, spacing: 0.85em)

  forest-cover(
    title: title, subtitle: subtitle, meta: meta,
    collection: collection, plate: plate, code: code,
  )

  counter(page).update(1)
  body
}

// Pandoc's Typst writer emits `#horizontalrule`; Typst has no such builtin.
#let horizontalrule = {
  v(3mm)
  align(center)[
    #line(start: (32%, 0%), end: (68%, 0%), stroke: 0.5pt + forest-hair)
  ]
  v(3mm)
}

// Pandoc definition lists
#show terms.item: it => block(breakable: false)[
  #text(weight: "bold")[#it.term]
  #block(inset: (left: 1.5em, top: -0.4em))[#it.description]
]
