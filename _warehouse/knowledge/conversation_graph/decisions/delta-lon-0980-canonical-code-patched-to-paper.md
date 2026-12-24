---
name: delta-lon-0980-canonical-code-patched-to-paper
type: decision
tags: [trusti, delta-lon, protected-constant, p00, regression-guard, ctod9, longevity, research-bible]
relevance: [board-cto-platform, senior-developer, ceo-agora-protocol, board-domain-expert-m2m-ai]
strength: 9
date: 2026-07-15
source-session: 165968ab
workspace: genesis_holdings
status: resolved
related: [[theorem-o3-canonical-values]], [[p00-certified-pdf-only-surviving-source]], [[two-boards-different-copies-same-paper]]
---

# δ_lon = 0.980 is canonical — patch the code to match the paper

## Plain outline of what this is
TRUSTI scores agents on seven components; one of them is **longevity**. `δ_lon` is its decay constant
— how fast the longevity signal ages. The **paper locks it at 0.980**. The recovered production code
predates that derivation and carries an older value, so **the running code disagreed with the proof.**
It needed Guardian authorisation only because `trusti.py` is a protected file whose locked constants
require sign-off to change.

## The ruling (Guardian, 15/07/2026 — recorded, APPROVED)
> *"0.980 is canonical, patch the code to match, carry the W(0.980)≈17.8 regression guard."*

Recorded at
`C:\Users\Laurien\Downloads\genesis_holdings\boards\GUARDIAN_RULINGS_2026-07-15_BM5_DECISIONS.md`.
Booked by the Guardian for execution on the morning of 16/07/2026.

## Two things the implementer must know or they will think they have found bugs

**1. 0.980 is canonical by adoption, not by uniqueness.** Round 5 (`R5-P00-8`) corrected an
overclaim: §2.2 said 0.980 was "the only value satisfying all three constraints." It is not — the
feasibility interval is **[0.972, 0.985]** and **0.975 also satisfies all three**. The certified paper
now describes 0.980 as *the adopted interior value*. This is a **better** position to defend, not a
weaker one.

**2. W(0.980) = 17.8 does not follow from the closed-form entropy expression printed beside it** —
that yields **17.2**. The stated 17.8 comes from the analytical + numerical sweep including the
`correction(n)` term, per Research Bible **[T2-006]**. Round 5 (`R5-P00-9`) **annotated rather than
changed** it because **17.8 is load-bearing**: it is *K* in the Theorem 1 β-threshold calibration and
a locked Appendix A constant. Anyone re-deriving it from the closed form alone will get 17.2 and
think they have found a defect. **The approved regression guard W(0.980) ≈ 17.8 is correct.**

**Also confirmed (`R5-P00-2`):** `α_lon = 0.020` and `δ_composite = 0.995` per Research Bible
**[T2-001]** — consistent with the approved patch.
