#!/usr/bin/env python3
"""
shoot.py — render an HTML page in a headless browser, capture it, and report
console errors. This is the "look in the mirror" step: never ship a web page you
haven't actually looked at rendered.

Why this exists: a design that reads fine in source can overflow, mis-layer,
clip, or throw JS errors once rendered. A picture is worth 1000 tokens. Run this,
`view` the PNGs it writes, critique your own work, fix, and re-run.

Setup (run once per session):
    pip install playwright --break-system-packages -q
    python -m playwright install chromium

Usage:
    # Full page, default 1440x900 desktop, motion ON:
    python shoot.py /path/to/page.html

    # Reduced motion (skips preloaders / scroll-pins so every section is
    # visible in one static capture — great for a fast all-sections review):
    python shoot.py page.html --reduced

    # Capture specific sections by CSS selector, scrolled into view:
    python shoot.py page.html --sel "#hero" --sel "#pricing" --sel "footer"

    # Scroll to a pixel offset and capture (good for mid-animation states like
    # a scroll-driven canvas halfway through its growth):
    python shoot.py page.html --at 2600 --at 5200

    # Mobile viewport:
    python shoot.py page.html --w 390 --h 844

Outputs land next to the page (or --out DIR). Tall full-page shots are auto-
sliced into ~1800px chunks (c0.png, c1.png, ...) because `view` rejects images
over 8000px tall. Console errors and page errors are printed at the end — treat
any as a blocker before shipping.
"""
import argparse, asyncio, os, sys

def slice_tall(path, out_dir, chunk=1800):
    try:
        from PIL import Image
    except ImportError:
        os.system("pip install pillow --break-system-packages -q")
        from PIL import Image
    im = Image.open(path); w, h = im.size
    if h <= 7000:
        return [path]
    parts = []
    for i, y in enumerate(range(0, h, chunk)):
        p = os.path.join(out_dir, f"c{i}.png")
        im.crop((0, y, w, min(y + chunk, h))).save(p)
        parts.append(p)
    return parts

async def run(args):
    from playwright.async_api import async_playwright
    page_path = os.path.abspath(args.page)
    out_dir = args.out or os.path.dirname(page_path) or "."
    os.makedirs(out_dir, exist_ok=True)
    url = page_path if page_path.startswith("http") else "file://" + page_path

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx_kw = {"viewport": {"width": args.w, "height": args.h}}
        if args.reduced:
            ctx_kw["reduced_motion"] = "reduce"
        page = await browser.new_page(**ctx_kw)

        errors = []
        page.on("console", lambda m: errors.append("CONSOLE: " + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append("PAGEERROR: " + str(e)))

        await page.goto(url)
        await page.wait_for_timeout(args.wait)

        written = []
        if args.sel:
            for i, sel in enumerate(args.sel):
                try:
                    top = await page.evaluate(f"(document.querySelector({sel!r})||{{}}).offsetTop ?? 0")
                    await page.evaluate(f"window.scrollTo(0,{top})")
                    await page.wait_for_timeout(900)
                    fp = os.path.join(out_dir, f"sel_{i}.png")
                    await page.screenshot(path=fp)
                    written.append(fp)
                except Exception as e:
                    print(f"  ! selector {sel} failed: {e}")
        elif args.at:
            for i, y in enumerate(args.at):
                await page.evaluate(f"window.scrollTo(0,{y})")
                await page.wait_for_timeout(900)
                fp = os.path.join(out_dir, f"at_{y}.png")
                await page.screenshot(path=fp)
                written.append(fp)
        else:
            fp = os.path.join(out_dir, "full.png")
            await page.screenshot(path=fp, full_page=True)
            written = slice_tall(fp, out_dir)

        await browser.close()

    print("WROTE:")
    for f in written:
        print("  " + f)
    print("\nCONSOLE / PAGE ERRORS:", "none — clean" if not errors else "")
    for e in errors[:20]:
        print("  " + e)
    if errors:
        print("\n^ Treat these as blockers. A page that throws on load is not done.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--out", default=None)
    ap.add_argument("--w", type=int, default=1440)
    ap.add_argument("--h", type=int, default=900)
    ap.add_argument("--wait", type=int, default=3500, help="ms to wait after load (let preloaders/anims settle)")
    ap.add_argument("--reduced", action="store_true", help="emulate prefers-reduced-motion")
    ap.add_argument("--sel", action="append", help="CSS selector to scroll to & shoot (repeatable)")
    ap.add_argument("--at", action="append", type=int, help="scroll Y offset to shoot (repeatable)")
    args = ap.parse_args()
    asyncio.run(run(args))
