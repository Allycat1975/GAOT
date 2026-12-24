"""Markdown → Typst → PDF in the theforest.digital visual DNA.

Pipeline:  .md  --pandoc-->  Typst body  --forest.typ-->  museum-grade PDF

Why Typst rather than a hand-rolled PDF writer: tables. Typst lays them out
natively — no manual height measurement, no clipped cells, no overflow. The
previous fpdf approach measured row heights by hand and got them wrong.

Usage:
    python build_forest_pdf.py <file.md> [...] [--outdir DIR] [--label "TEXT"]
    python build_forest_pdf.py --glob "banking/*.md" --label "Banking Sector Study"
"""

from __future__ import annotations

import argparse
import glob as globlib
import hashlib
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import typst

SKILL_DIR = Path(__file__).resolve().parent
ROOT = SKILL_DIR.parents[2]   # …/_warehouse/skills/<skill>/ → genesis_holdings/
PLATES_DIR = SKILL_DIR / "plates"
# Poppins — the face used throughout the Civilisation Principle whitepaper,
# which is the reference document for this house style.
FONT_DIR = ROOT / "aria_civ" / "fonts"

# e-sumi plates supplied by the Guardian 13/08/2026 and living in plates/.
# Do NOT substitute the cinematic FOREST film art in `forest_launch/media_raw/` —
# it is a different visual language and looks absurd on a sector study.
USE_PLATES = True

# Thematic pairing — matched against a keyword in the plate's filename.
PLATE_THEMES = [
    (r"seed|first|origin|found|charter|principle|belief", "seed"),
    (r"network|mycel|connect|protocol|souk|agora|partner|knot|bond", "knot"),
    (r"harvest|outcome|result|revenue|yield|return|commercial|fruit|market", "fruiting"),
    (r"regulat|complian|infrastructure|substrate|soil|rock|legal|risk", "soil"),
    (r"plan|roadmap|programme|build|growth|phase|launch|sprint", "rain"),
]


def discover_plates() -> list[Path]:
    """Plates to use, preferring the prepared derivatives.

    `prepare_plates.py` writes into plates/_prepared/ — ground lifted to match the
    page parchment so the image melts into the paper instead of reading as a pasted
    rectangle, and re-encoded at a sane weight. Falls back to the raw originals if
    the prepare step has not been run.
    """
    prepared = PLATES_DIR / "_prepared"
    for folder in (prepared, PLATES_DIR):
        if folder.is_dir():
            found = sorted(
                p for p in folder.iterdir()
                if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
            )
            if found:
                return found
    return []


def choose_plate(md_path: Path, title: str) -> Path | None:
    """Pick a plate by document subject. The image should mean something."""
    if not USE_PLATES:
        return None
    plates = discover_plates()
    if not plates:
        return None

    hay = f"{md_path.stem} {title}".lower()
    for pattern, keyword in PLATE_THEMES:
        if re.search(pattern, hay):
            for p in plates:
                if keyword in p.stem.lower():
                    return p

    digest = int(hashlib.sha256(md_path.stem.encode()).hexdigest(), 16)
    return plates[digest % len(plates)]


def parse_front_matter(lines: list[str]):
    """Title, subtitle, metadata lines, and the index where the body begins.

    These documents open with an H1 title followed by H2/H3 metadata lines, then a
    horizontal rule. That material belongs on the cover, not repeated in the body.
    """
    title, subs, i = None, [], 0
    while i < len(lines):
        raw = lines[i].rstrip()
        s = raw.strip()
        if not s:
            i += 1
            continue
        if raw.startswith("# ") and title is None:
            title = raw[2:].strip()
            i += 1
            continue
        if title is not None and re.match(r"^#{2,3} ", raw):
            subs.append(raw.lstrip("#").strip())
            i += 1
            continue
        if re.fullmatch(r"-{3,}", s) and title is not None:
            return title, subs, i + 1
        break
    return title, subs, i


def clean_inline(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return text.strip()


def typst_str(s: str) -> str:
    """Escape a Python string for a Typst string literal."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


ZWSP = "​"


def soften_code_spans(md: str) -> str:
    """Insert zero-width spaces into long inline-code spans.

    Typst will not break monospace runs at arbitrary points, so a long file path in
    a narrow table cell overflows the column. A ZWSP after each path separator gives
    the layout engine somewhere legal to break, without altering the visible text.
    """
    def fix(m: re.Match) -> str:
        inner = m.group(1)
        if len(inner) < 22:
            return m.group(0)
        # Never break after a backslash: inside a table cell it is escaping the
        # next character (usually a pipe), and a ZWSP between them voids the
        # escape, so pandoc reads a column boundary that isn't there.
        softened = re.sub(r"([/_.\-])", r"\1" + ZWSP, inner)
        return f"`{softened}`"

    return re.sub(r"`([^`\n]+)`", fix, md)


def md_to_typst_body(md_body: str) -> str:
    out = subprocess.run(
        ["pandoc", "-f", "gfm+pipe_tables", "-t", "typst", "--wrap=preserve"],
        input=md_body, capture_output=True, text=True, encoding="utf-8",
    )
    if out.returncode != 0:
        raise RuntimeError(f"pandoc failed: {out.stderr[:400]}")
    body = out.stdout
    # Pandoc emits heading anchors we don't use; they clutter and can collide.
    body = re.sub(r"^<[a-z0-9\-]+>\s*$", "", body, flags=re.MULTILINE)
    # Pandoc centre-aligns every table column. Centred prose in a data table is
    # hard to scan and reads as amateur typesetting — force ragged-right. The
    # pattern only matches the table `align:` parameter, never `align(center)[…]`.
    body = re.sub(r"align:\s*\([a-z,\s]+\),", "align: left,", body)
    return body


def build(md_path: Path, out_dir: Path, label: str, collection: str) -> Path:
    raw = md_path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    title, subs, body_start = parse_front_matter(lines)
    title = clean_inline(title) if title else md_path.stem.replace("_", " ").title()
    subtitle = clean_inline(subs[0]) if subs else None
    meta = [clean_inline(s) for s in subs[1:5]]

    body_md = "\n".join(lines[body_start:])
    body_typ = md_to_typst_body(soften_code_spans(body_md))

    plate = choose_plate(md_path, title)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")
    short = hashlib.sha256(md_path.name.encode()).hexdigest()[:6].upper()

    meta_arr = "(" + ", ".join(typst_str(m) for m in meta) + ("," if len(meta) == 1 else "") + ")"

    preamble = f'''#import "forest.typ": *

#show: forest-doc.with(
  title: {typst_str(title)},
  subtitle: {typst_str(subtitle) if subtitle else "none"},
  meta: {meta_arr},
  collection: {typst_str(collection)},
  plate: {typst_str(plate.relative_to(SKILL_DIR).as_posix()) if plate else "none"},
  code: {typst_str(f"{stamp}  ·  {short}  ·  CF4A2C")},
  footer-label: {typst_str(label)},
)

'''

    # Compile inside the skill directory so `forest.typ` and `plates/` resolve.
    with tempfile.NamedTemporaryFile(
        "w", suffix=".typ", dir=SKILL_DIR, delete=False, encoding="utf-8"
    ) as fh:
        fh.write(preamble + body_typ)
        tmp = Path(fh.name)

    # Plates are referenced by bare filename; make them resolvable next to the .typ.
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = out_dir / (md_path.stem + ".pdf")
        typst.compile(
            str(tmp), output=str(pdf_path), root=str(SKILL_DIR),
            font_paths=[str(FONT_DIR)],
        )
        return pdf_path
    finally:
        tmp.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Forest Documenter — Markdown → PDF")
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--glob", action="append", default=[])
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--label", default="Genesis Holdings")
    ap.add_argument("--collection", default="Genesis Holdings")
    args = ap.parse_args()

    targets = list(args.files)
    for pattern in args.glob:
        targets += [Path(p) for p in sorted(globlib.glob(str(ROOT / pattern)))]
    if not targets:
        ap.error("no input files")

    failures = []
    for md in targets:
        try:
            out = build(md, args.outdir, args.label, args.collection)
            print(f"OK    {out.name}")
        except Exception as exc:                      # noqa: BLE001
            failures.append(md)
            msg = str(exc).replace("\n", " ")[:300]
            print(f"FAIL  {md.name} — {type(exc).__name__}: {msg}")

    print(f"\n{len(targets) - len(failures)}/{len(targets)} built")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
