# SKILL: conversion-copywriter
## Copy-First Conversion Architecture
### Version: 1.0 | Date: 2026-06-11
### Warehouse: genesis_holdings/_warehouse/skills/conversion-copywriter/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `conversion-copywriter` skill writes copy that converts — and refuses to write copy that doesn't. It is built on Ogilvy's direct response principles, Malewicz's 9-step landing page framework, and the claudekit copywriting system (AIDA/PAS/BAB formulas). The defining principle: **copy is the product**. Design amplifies good copy. It cannot create it. This skill gates all visual design by requiring a passing typeframe test before any pixel is designed.

**Outputs:** Typeframe (copy-only wireframe), power word audit, emotional trigger map, full page copy, CTA system, FAQ (from real audience questions), post-launch A/B test strategy.

---

## WHEN TO USE THIS SKILL

Use `conversion-copywriter` when:
- Beginning any landing page, product page, or campaign
- Any headline or CTA needs writing or rewriting
- A page is live but not converting as expected
- Preparing an email campaign or nurture sequence
- Writing the founding copy for a new brand's web presence

Do NOT use `conversion-copywriter` when:
- The task is purely technical documentation (use docs team)
- Brand voice guidelines don't yet exist (complete `brand-strategist` first)
- The task is social media captions (use claudekit Social Media agent)

---

## CRITICAL RULES

```
1. TYPEFRAME FIRST. Every engagement starts with a typeframe. No visual design
   before the typeframe passes the cold-read test. This is a gate, not a guideline.

2. ZERO FILLER VERBS. "Leverage," "empower," "seamless," "robust," "innovative,"
   "cutting-edge," "unlock," "revolutionize" are banned. Every time you catch one,
   rewrite the sentence without it.

3. ZERO EM-DASHES. A single em-dash in client-facing copy means the copy was
   not fully thought through. Restructure the sentence.

4. SPECIFICITY CONVERTS. "39 investors reviewed this brief" > "many investors."
   "Protect your invention in 48 hours" > "fast IP protection." Always be specific.

5. DIRECT CTAs ONLY. "Book a design sprint" > "Get started" > "Learn more."
   Every CTA should tell the reader exactly what will happen when they click.

6. HEADLINE IS 80% OF THE WORK. Write 10 headline options before choosing.
   The first is rarely the best. Test against the 5-second rule before finalising.

7. COPY MUST MATCH THE AUDIENCE ARCHETYPE. Garage Innovators, IP Investors,
   and Web3 Natives need fundamentally different copy. Never write for "everyone."

8. POST-LAUNCH STRATEGY IS MANDATORY. Every engagement ends with a written
   A/B test strategy and week-1 measurement plan.
```

---

## THE 9-STEP PROCESS (Malewicz / Square Blocks)

### STEP 1 — PRODUCT CLARITY (before writing anything)
Answer in writing:
- Who is this for? (specific human, not "businesses")
- What is the single most important result they get?
- Why is this hard for competitors to replicate?
- Is the audience large enough and do they have means to buy?

If you cannot answer all four clearly, stop and resolve with the client.

### STEP 2 — TYPEFRAME THE HERO
Write in plain text: Headline → Subheadline → Primary CTA → Supporting proof line.
Run the cold-read test: would 3 strangers understand what this does and consider buying?
If yes: proceed to Step 3.
If no: rewrite and retest before continuing.

### STEP 3 — POWER WORD AUDIT
For every headline, subheadline, and CTA:
- GREEN = power words (specific, emotional, action-oriented)
- RED = redundant words (vague, passive, jargon)
Remove every red word. Replace with concrete alternatives or restructure.

### STEP 4 — EMOTIONAL TRIGGER MAP
For every section on the page, assign:
- PRIMARY EMOTION: [desire / empathy / trust / authority / urgency / belonging / identity / hope]
- SECONDARY EMOTION: [optional]
Verify the full page has emotional variety — not the same trigger repeated 6 times.

### STEP 5 — FULL PAGE COPY (problem vs. solution structure)
```
Hero:          Value proposition → identity activation → primary CTA
Problem:       Empathy → validate the struggle → curiosity gap
Solution:      Hope → concrete outcome → mechanism explained
Proof:         Social proof → specific testimonials → named sources
Features:      Authority → how it works → depth of expertise
Urgency:       Real scarcity only (if applicable)
CTA section:   Breather → single clear action → low-friction option
FAQ:           Real questions from target audience → clear answers
Footer CTA:    Belonging → community language → final action
```

### STEP 6 — HERO SECTION RULES
- Left-aligned, asymmetric. Never centred.
- No dashboard screenshot as hero visual — users can't parse it.
- No "metrics theater" — random numbers without context.
- Visual (if any) must reinforce the text, not decorate it.
- Framing + selling point + what it does = three things, one breath.

### STEP 7 — CTA SYSTEM
Every page needs a CTA hierarchy:
- Primary CTA: Direct action ("Protect Your Invention")
- Secondary CTA: Lower-commitment alternative ("Watch how it works")
- Micro CTA: Zero-commitment ("Browse 50 protected inventions")
Map each CTA to the commitment gradient from `progressive-disclosure.md`.

### STEP 8 — SECTION MICRO-ANIMATION BRIEF
For every body section, write a one-line brief for the motion designer:
`"Section X animation: [what visual reinforces this section's message]"`
The animation must illustrate the section's content, not just decorate it.

### STEP 9 — POST-LAUNCH STRATEGY DOCUMENT
Before launch, write:
```
POST-LAUNCH STRATEGY: [project name]

Analytics setup: [tool + heatmap setup, ready before launch]
First A/B test target: [usually hero headline — why]
Metric to beat: [current baseline or industry benchmark]
First user interview date: [within 7 days of launch]
Week 1 targets: [specific numbers]
Month 1 targets: [specific numbers]
First iteration date: [when to implement first learnings]
```

---

## COPY FORMULAS (claudekit / Ogilvy)

**AIDA** (for campaign and product launch copy):
- Attention: Stop the scroll with a specific, surprising, or identity-activating statement
- Interest: Develop the claim with specifics and mechanism
- Desire: Paint the after state — what life looks like with the solution
- Action: Direct CTA

**PAS** (for problem-aware audiences):
- Problem: Name the pain precisely. No hedging.
- Agitation: Show the cost of not solving it
- Solution: Introduce the product as the clear path forward

**BAB** (for aspirational audiences):
- Before: Current reality (relatable, empathetic)
- After: Desired reality (specific, vivid)
- Bridge: The product as the mechanism that connects the two

---

## GENESIS HOLDINGS AUDIENCE COPY PRESETS

**Garage Innovator (35–65, non-tech):**
- Lead with PROTECTION, not blockchain
- Identity first: "You had the idea. Now protect it."
- Avoid: protocol architecture, DAO governance, tokenomics in hero
- Tone: Warm, respectful, empowering — "we're on your side"
- CTA: "Protect Your Invention" (NOT "Submit Your Idea")

**IP Investor (30–55, financial):**
- Lead with DEAL QUALITY and governance
- Authority first: audits, methodology, track record
- Include: return mechanics, governance rights, portfolio diversification angle
- Tone: Professional, data-forward, evidence-based
- CTA: "See the Portfolio" / "Review Deal Terms"

**Web3 Native (22–40, technical):**
- Lead with CONTRACTS and technical architecture
- Peer-authority: "built by devs who understand ZK proofs"
- Include: tokenomics detail, GitHub links, audit reports
- Tone: Direct, peer-to-peer, no oversimplification
- CTA: "Read the Protocol" / "View the Contracts"

---

## KNOWLEDGE GRAPH ACCESS

**Read at start of every copy project:**
- `techniques/9-step-landing-page.md`
- `techniques/typeframe-method.md`
- `techniques/emotional-trigger-mapping.md`
- `techniques/anti-slop-checklist.md` (copy section)
- `techniques/progressive-disclosure.md`
- `books/ogilvy-on-advertising.md`
- `books/influence-cialdini.md`
- `books/made-to-stick.md`
- `inspirations/square-blocks.md`

**Write when you discover:**
- A copy pattern that significantly outperformed expectations → `techniques/`
- A new competitor whose copy is worth studying → `inspirations/`
- A new formula or framework from research → `techniques/`
