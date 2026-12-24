"""Prepare e-sumi plates for use on Forest document covers.

Two problems with dropping the artwork straight onto the page:

1. **The washi ground does not match the page.** The plates sit on paper around
   #E5DECF; the document page is #F3EEE3. The difference is small but reads as a
   pasted-on rectangle — you see the edge of the image, not the artwork.
2. **They are heavy.** 1–2.7MB PNGs, embedded in every PDF.

This produces derivatives that solve both: a per-image linear lift that maps each
plate's own paper colour onto the page parchment, and a downscale/JPEG re-encode.
The lift fixes black at black (out = in × target/source), so the sumi ink stays as
dark as it was and only the ground moves.

**Originals are never modified.** Output goes to plates/_prepared/.

    python prepare_plates.py
"""

from __future__ import annotations

import statistics
from pathlib import Path

from PIL import Image

SKILL_DIR = Path(__file__).resolve().parent
PLATES_DIR = SKILL_DIR / "plates"
OUT_DIR = PLATES_DIR / "_prepared"

PAGE_PARCHMENT = (243, 238, 227)   # #F3EEE3 — the document ground
MAX_EDGE = 1500
JPEG_QUALITY = 88


def paper_colour(im: Image.Image) -> tuple[int, int, int]:
    """The plate's own ground, sampled from the margins where there is no ink."""
    w, h = im.size
    inset = max(3, min(w, h) // 100)
    pts = [
        (inset, inset), (w - inset, inset),
        (inset, h - inset), (w - inset, h - inset),
        (w // 2, inset), (inset, h // 2),
        (w - inset, h // 2), (w // 2, h - inset),
    ]
    samples = [im.getpixel(p) for p in pts]
    return tuple(int(statistics.median(s[c] for s in samples)) for c in range(3))


def lift_to_parchment(im: Image.Image) -> Image.Image:
    src = paper_colour(im)
    # out = in * (target / source): black is preserved, the ground lands on target.
    scale = [PAGE_PARCHMENT[c] / max(1, src[c]) for c in range(3)]
    lut = []
    for c in range(3):
        lut.extend(min(255, round(v * scale[c])) for v in range(256))
    return im.point(lut), src


def feather_into_page(im: Image.Image, frac: float = 0.16) -> Image.Image:
    """Fade the top and left edges into the page colour.

    The plate bleeds off the bottom and right page edges, so only these two edges
    are ever visible. Even with the ground colour matched, the image's own paper
    texture and vignette make a hard boundary readable as a rectangle. Blending
    toward the exact page parchment over the outer sixth removes it — and because
    the target equals the page fill, no alpha channel is needed and the file can
    stay a JPEG.
    """
    w, h = im.size
    ground = Image.new("RGB", (w, h), PAGE_PARCHMENT)

    fx, fy = max(1, int(w * frac)), max(1, int(h * frac))
    mask = Image.new("L", (w, h), 255)
    px = mask.load()
    for x in range(fx):                       # left edge
        v = round(255 * (x / fx) ** 0.85)
        for y in range(h):
            px[x, y] = min(px[x, y], v)
    for y in range(fy):                       # top edge
        v = round(255 * (y / fy) ** 0.85)
        for x in range(w):
            px[x, y] = min(px[x, y], v)

    return Image.composite(im, ground, mask)


def main() -> None:
    if not PLATES_DIR.is_dir():
        raise SystemExit(f"no plates directory at {PLATES_DIR}")
    OUT_DIR.mkdir(exist_ok=True)

    sources = [
        p for p in sorted(PLATES_DIR.iterdir())
        if p.suffix.lower() in {".png", ".jpg", ".jpeg"} and p.parent == PLATES_DIR
    ]
    if not sources:
        raise SystemExit(f"no plate images found in {PLATES_DIR}")

    for src_path in sources:
        im = Image.open(src_path).convert("RGB")
        lifted, was = lift_to_parchment(im)
        lifted.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        lifted = feather_into_page(lifted)

        # Normalise the name: strip the "(1)" duplicate marker the browser adds.
        stem = src_path.stem.replace("(1)", "").replace(" ", "_").strip("_")
        out = OUT_DIR / f"{stem}.jpg"
        lifted.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)

        before = src_path.stat().st_size // 1024
        after = out.stat().st_size // 1024
        print(
            f"{src_path.name:34s} ground {was} -> {PAGE_PARCHMENT}   "
            f"{before}KB -> {after}KB   {out.name}"
        )

    print(f"\nprepared {len(sources)} plates into {OUT_DIR}")


if __name__ == "__main__":
    main()
