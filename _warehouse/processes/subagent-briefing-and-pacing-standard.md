# SUBAGENT BRIEFING & PACING STANDARD
## Five reusable lessons from the DBread stand-up session (2026-07-31 → 2026-08-02)
### Owner: whichever avatar/thread dispatches subagents. Read before firing parallel research agents.

This process exists because these five things each cost real time or money once,
in the same session, and are all avoidable next time with a one-line briefing change
or a standing habit. None of these are hypothetical — each has a concrete incident
below.

---

## 1. Always state ownership explicitly when briefing a subagent about an internal venture

**Incident:** An Explore agent asked to catalogue Genesis Holdings research for
"DBread" (a new internal operating company) refused outright, correctly flagging
that "strip IP and resell via a separate branded venture" reads as IP laundering
when the ownership relationship isn't stated. The refusal was reasonable *given
what it was told* — a subagent has no access to the parent conversation's context,
only what's in its prompt.

**Rule:** any prompt that asks an agent to extract, strip, or repackage IP for a
"new venture," "spin-off," "separate brand," or similar, MUST state explicitly,
in the prompt itself, who owns both sides. One sentence is enough: *"X is a
subsidiary/internal company wholly owned by [the same entity/Guardian] that owns
the source IP — this is internal brand architecture, not a transfer to an
unrelated third party."* Do not assume the agent can infer this from your own
belief that it's obvious.

**Applies to:** DBread specifically, and any future internal spin-off, white-label,
or "strip the brand and resell" exercise anywhere in the Group.

---

## 2. Pace parallel research sweeps against the session rate limit

**Incident:** three parallel Explore-agent sweeps fired in one turn exhausted the
session's API rate limit mid-run ("You've hit your session limit · resets 6pm
Africa/Johannesburg"), killing the third agent with only a partial result.

**Rule:** heavy, multi-tool-call Explore/general-purpose agents are expensive.
Firing more than ~2-3 in a single burst risks a mid-run limit hit that wastes the
tokens already spent and leaves a gap that has to be re-run later anyway. Prefer:
run the highest-priority sweep(s) first, foreground, actually use the result, then
decide if a second wave is still needed — rather than firing every sweep you can
think of in one shot. See also `usage-efficiency-protocol.md`, which this
reinforces at the subagent-dispatch layer specifically.

---

## 3. Ship a rendered visual preview alongside any commercial or design proposal, not just a written spec

**Incident:** after a full written ARIA-study-style commercial report, the direct
Guardian feedback was "its difficult to visualise from a .md file." Every session
after that point which produced an actual `Artifact` preview (landing page,
dashboard, brand concept) got immediate, specific, actionable feedback; markdown-only
proposals did not.

**Rule:** for any new product/offer, brand concept, or dashboard-shaped status
update, build a real rendered preview (the `Artifact` tool, an HTML mockup, or
equivalent) alongside — not instead of — the written spec. Treat "I described it in
a doc" as an incomplete deliverable for anything visual or commercial-facing.

---

## 4. Pull real market-rate evidence before finalizing any new offer's price

**Incident:** every DBread offer priced against a live `WebSearch` comp (e.g.
Fiverr/Upwork listings for comparable backtest-audit services, $100-500) shipped
with a defensible, evidence-cited price and a real margin proof. This took one
search call per offer and cost nothing else.

**Rule:** before setting a price on a new product, run at least one search for
live comparable listings or rate cards, and cite what you found (even if the
citation is "no direct comp found, price is a bounded assumption"). Don't invent a
price from priors alone when a five-second search can grounds-truth it.

---

## 5. Track third-party vendor capacity as a named dependency, not an assumption

**Incident:** an offer concept (Assay, AI-art provenance drops) assumed fal.ai
image generation was available; a live `run_model` call failed with "User is
locked. Reason: Exhausted balance." The gap was real, cheap to discover (one
failed API call), and would have caused a silent failure at the worst possible
moment — mid-delivery to a paying customer — if not checked until then.

**Rule:** any offer whose delivery depends on a paid third-party API (fal.ai,
Stripe, a data vendor, etc.) should have that dependency checked — a real call,
not an assumption it's funded/working — before the offer is priced or promised
to a buyer, and the check result recorded (even "unverified, flagged") in the
offer's own documentation.

---

*Written 2026-08-02 during the DBread build. Add new entries here as new
subagent-dispatch or pacing failure modes are found — don't create a second file
for the same category of lesson.*
