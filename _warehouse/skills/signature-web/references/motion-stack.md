# Motion stack & signature patterns

Battle-tested scaffolding for high-craft, motion-rich pages. **This is a starting
point, not a template to clone.** The structural pieces (smooth scroll, reveal
system, reduced-motion fallback) are safe to reuse verbatim because they're
plumbing. The *expressive* parts — what the signature does, how type moves, what
the page argues — must be invented per brief, or you've just shipped another
template. Read `## Anti-pattern checklist` at the end before you finish.

## Contents
- The stack (libraries + why)
- Self-contained page skeleton
- Smooth scroll (Lenis) — frictionless feel
- Reveal system (split-text + scroll fades)
- Preloader
- Custom cursor + magnetic buttons
- Scroll-velocity skew
- Scroll-driven `<canvas>` (the generative-signature engine)
- Counters, marquee, SVG path-draw, value-flow
- Quality floor (reduced motion, responsive, focus)
- Anti-pattern checklist

---

## The stack

For a standalone HTML deliverable the user opens in a browser, load from CDN:

- **GSAP** + **ScrollTrigger** — the animation + scroll-trigger workhorse. cdnjs.
- **Lenis** — smooth/inertial scroll. This single library is what makes a page
  *feel* expensive and "frictionless"; it is the highest-leverage motion choice
  you can make. unpkg/jsdelivr/cdnjs.

```html
<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/lenis/1.1.13/lenis.min.js"></script>
```

Note: GSAP's `ScrollSmoother` and `SplitText` are premium plugins not on free
CDNs — use Lenis for smoothing and a tiny manual split (below) instead.

If you're building inside the React/HTML *artifact sandbox* (not a file the user
opens directly), only `cdnjs.cloudflare.com` is reliably allowed and browser
storage APIs are forbidden — keep all state in memory.

---

## Self-contained page skeleton

One file. CSS custom properties drive the whole palette so a direction change is
a few-line edit. Sentinel at top guards everything on reduced-motion + touch.

```html
<style>
:root{
  /* derive every value from your design plan — don't ship these names */
  --bg:#07090F; --ink:#EDEFF6; --accent:#FF6A2B;
  --ease:cubic-bezier(.22,1,.36,1);
}
*{margin:0;box-sizing:border-box}
.fade{opacity:0;transform:translateY(24px)}           /* JS reveals these     */
.reveal{overflow:hidden}.reveal>span{display:block}    /* line-mask for headings*/
@media(prefers-reduced-motion:reduce){
  *{animation:none!important;transition:none!important}
  .fade{opacity:1!important;transform:none!important}
  .reveal>span{transform:none!important}
}
</style>
<!-- markup -->
<script>/* libs above, then: */
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const TOUCH = matchMedia('(hover:none),(pointer:coarse)').matches;
</script>
```

---

## Smooth scroll (Lenis) + GSAP wiring

```js
let lenis;
if(!RM && window.Lenis){
  lenis = new Lenis({duration:1.15, easing:t=>Math.min(1,1.001-Math.pow(2,-10*t))});
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t*1000));
  gsap.ticker.lagSmoothing(0);
  // make in-page anchors use Lenis so nav clicks glide instead of jumping:
  document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener('click',e=>{
    const id=a.getAttribute('href');
    if(id.length>1){const el=document.querySelector(id); if(el){e.preventDefault(); lenis.scrollTo(el,{offset:0});}}
  }));
}
```

`duration` 1.0–1.3 reads calm and premium; below ~0.8 it stops feeling smooth.

---

## Reveal system

Manual line-mask split (no premium plugin). Wrap each heading line in
`.reveal > span`, then slide the inner span up from below its clipped parent:

```js
gsap.from('.hero .reveal>span', {yPercent:118, duration:1.05, ease:'power4.out', stagger:.09});
```

Generic scroll fades for everything else — one loop covers the whole page:

```js
gsap.utils.toArray('.fade').forEach(el=>{
  gsap.to(el,{opacity:1,y:0,duration:.95,ease:'power3.out',
    scrollTrigger:{trigger:el,start:'top 88%'}});
});
```

Restraint matters: a settle of `y:24→0` + fade is enough. Resist animating every
property; scattered effects read as AI-generated. One orchestrated hero sequence
beats twenty twitchy micro-moves.

---

## Preloader

Earns attention only if it does something on-brand in <1.5s (a counter, a
path drawing itself, a word resolving), then wipes away. Lock scroll while up.

```js
document.body.style.overflow='hidden';
// ...animate your loader...
gsap.timeline({onComplete(){document.body.style.overflow='';/* now boot() */}})
  .to('#preloader',{yPercent:-100,duration:.9,ease:'power4.inOut'});
```

Always run `boot()` (the thing that registers ScrollTrigger and builds the rest)
*after* the preloader finishes, and provide a reduced-motion path that skips the
loader entirely and boots immediately.

---

## Custom cursor + magnetic buttons

Disable both on touch. Cursor uses lerp-follow for weight; `mix-blend-mode`
makes it read on any background.

```js
if(!TOUCH){
  const ring=document.querySelector('.cur'); let mx=0,my=0,rx=0,ry=0;
  addEventListener('mousemove',e=>{mx=e.clientX;my=e.clientY});
  (function loop(){rx+=(mx-rx)*.2;ry+=(my-ry)*.2;ring.style.transform=`translate(${rx}px,${ry}px)`;requestAnimationFrame(loop)})();
}
if(!TOUCH && !RM){
  document.querySelectorAll('.btn').forEach(b=>{
    b.addEventListener('mousemove',e=>{const r=b.getBoundingClientRect();
      b.style.transform=`translate(${(e.clientX-r.left-r.width/2)*.25}px,${(e.clientY-r.top-r.height/2)*.35}px)`});
    b.addEventListener('mouseleave',()=>b.style.transform='');
  });
}
```

---

## Scroll-velocity skew

Subtle (cap ~6°). Big type that leans into scroll velocity then springs back
feels physical. Easy to overdo — keep the clamp tight.

```js
let sk=0; const els=gsap.utils.toArray('.h-sec, .marquee');
ScrollTrigger.create({onUpdate:self=>{
  const v=gsap.utils.clamp(-6,6,self.getVelocity()/-260);
  if(Math.abs(v)>Math.abs(sk)){sk=v;
    gsap.to(els,{skewY:sk,duration:.5,ease:'power3',overwrite:true,
      onComplete(){sk=0;gsap.to(els,{skewY:0,duration:.6,ease:'power3'})}});}
}});
```

---

## Scroll-driven `<canvas>` — the generative-signature engine

This is the pattern behind the strongest signatures (a system that *builds itself*
as you scroll: a growing plant, an assembling structure, particles resolving into
a logo, a network forming). Steps:

1. **Precompute the structure once** with a *seeded* PRNG so it's deterministic
   (same every load, debuggable). Each element gets a growth window `[g0,g1]`.
2. **Map scroll progress 0→1** to a global `growth` value via ScrollTrigger scrub
   over a tall section. The canvas can be `position:sticky;top:0;height:100vh`
   inside that tall section so it pins naturally *without* hijacking scroll
   (sticky preserves the frictionless feel; a hard pin can fight it).
3. **A rAF loop redraws** each frame, drawing each element partially based on how
   far `growth` has passed through its window. Add gentle idle motion (sway,
   twinkle) so it's alive even when still.

```js
function mulberry32(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}

ScrollTrigger.create({trigger:'.tall-section',start:'top top',end:'bottom bottom',
  scrub:.6, onUpdate:self=>{ window.__growth = self.progress; }});

// in your rAF loop: read window.__growth, redraw segments whose g0 < growth,
// partially drawing the in-progress one with lerp(a,b,(growth-g0)/(g1-g0)).
```

Always set DPR scaling (`canvas.width = clientWidth*DPR; ctx.setTransform(DPR,...)`)
or it's blurry on retina. On reduced motion, set `growth=1` and draw once — the
full result with no animation. `<canvas>` 2D is enough for most; reach for
WebGL/Three.js only when depth, lighting, or heavy particle counts justify it.

---

## Smaller motion utilities

- **Counters**: tween an object's value, write `toFixed(dec)` each `onUpdate`,
  fire on `scrollTrigger start:'top 88%'`. Tabular-nums font for no jitter.
- **Infinite marquee**: duplicate the inner HTML once, translate X in a ticker,
  reset at `-scrollWidth/2`.
- **SVG path-draw**: `strokeDasharray = strokeDashoffset = path.getTotalLength()`,
  then tween offset to 0. Great for signatures, sprouts, signatures-being-signed.
- **Animated value-flow diagram**: move a dot along `path.getPointAtLength()` and
  count up a number when it lands — good for "where the money goes" moments.

---

## Quality floor (non-negotiable, never announced)

- `prefers-reduced-motion`: kill animations, show end states, skip preloader.
- Responsive to ~360px: collapse multi-column to stacked, horizontal-scroll
  sections become vertical, sticky-canvas heights shrink, add a mobile CTA.
- Visible keyboard focus; real `<a>`/`<button>` for interactive things.
- Touch: no custom cursor, no magnetic, no hover-only reveals.
- **Zero console errors on load.** Render with `scripts/shoot.py` and read its
  error report; a page that throws is not done.

---

## Anti-pattern checklist (read before finishing)

- Did the motion *mean* something, or is it decoration? Every effect should map
  to the subject. Smooth scroll = "frictionless". Growth = "scaling". If an
  effect would fit equally on any site, it's filler — cut it.
- Is there exactly **one** signature, with everything else quiet around it? Two
  competing wow-moments cancel out.
- Did you avoid the three AI-default looks (cream+serif+terracotta;
  near-black+single-acid-accent; broadsheet hairline columns) *unless the brief
  asked for one*?
- Are the typefaces a deliberate pair for *this* subject, not your usual reach?
- Did you actually look at it rendered (shoot.py → view → fix), at desktop *and*
  mobile, with motion on *and* reduced?
