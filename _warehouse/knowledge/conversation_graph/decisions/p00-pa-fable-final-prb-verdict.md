---
name: p00-pa-fable-final-prb-verdict
type: decision
tags: [p00, p-a, prb, fable, arxiv, final-review, ip-disclosure, patent-gap]
relevance: [ceo_genesis_holdings, board-ip-specialist, legal-counsel]
strength: 10
date: 2026-07-20
source-session: 2d27140b
workspace: genesis_holdings
status: resolved
related: [[p00-certified-pdf-only-surviving-source]], [[p-a-patent-protection-gap]], [[p-a-arxiv-cleared-no-issue]], [[theorem-o3-canonical-values]]
---

# P00 and P-A — Fable's FINAL pre-submission PRB verdicts (Round 6 / Round 5, 20/07/2026)

## Verified against primary source
Read directly from `_peer_review/reviews/R_P00_Round6_FINAL_2026-07-20.md` and
`_peer_review/reviews/R_PA_Round5_FINAL_2026-07-20.md` (both dated 2026-07-20, reviewer Claude
Fable 5, Board Lead, full 6-stream pass, independently re-derived rather than trusting prior
rounds' arithmetic).

## P00 — PASS, 8.725/10, zero fatal flags
Weighted: CL 9.0 · EC 8.5 · FI 9.0 · AD 9.0 · RV 8.0. Fable independently re-derived Theorem O3
(2×0.04/(1−0.08)=0.087, bound ±0.35%), M(40)=1.097, the N=43 escape-velocity crossover, and both
β²⁶ annualisations — all confirmed correct in the certified text. **OPEN-1 (Theorem 6.1 heuristic
admissibility) is genuinely closed**, not just asserted closed. Produced a 39-item reconstruction
delta (exact old→new strings, P0–P3 priority) so the corrected `.tex` can be rebuilt and diffed
against the certified PDF — see [[p00-certified-pdf-only-surviving-source]] for why that diff
matters (the only certified artifact is the PDF; every `.tex` on disk is pre-Round-4).

## P-A — content PASS, 8.575/10 — BUT a live, hard governance gate found
Weighted: CL 8.5 · EC 8.5 · FI 9.0 · AD 8.5 · RV 8.0. Content-wise clean (zero fatal flags on the
science). **The material finding of this round is IP-disclosure timing, not content quality**:
Fable read both PPAs directly rather than trusting a summary. PC-1 (filed 2026-06-07) covers only a
superseded four-component formula. **PC-1B (drafted 2026-07-11, the five-component NC v2.0 formula
that is the entire subject of Paper A) was, at review time, NOT FILED** — and PC-1B's own text
states, in its own words: *"Do not permit public disclosure of the NC v2.0 formula... before this
application, or an equivalent, is filed."* Every equation in Paper A §4.2–§5.4, plus the fully
worked numerical example (§6.1–6.2, "the highest-risk single element" — enablement-grade
disclosure), carried zero patent priority at review time.

## Relationship to existing nodes — confirms, sharpens, does not contradict
This does **not** contradict [[p-a-arxiv-cleared-no-issue]] (that node correctly states the
*peer-review* status is clean) — it sharpens and independently re-confirms
[[p-a-patent-protection-gap]] (already correctly identified 2026-07-12 as the real blocker) with an
exact claim-by-claim exposure table and a hard deadline framing ("do not publish before filing" in
the applicant's own PPA draft). By 24/07 the LEX board had cleared PC-1B with 8 editorial fixes and
prepared a CIPC filing copy — see the queue record in `QUEUE_2026-07-24_0600.md` — but actual filing
completion was not confirmed as of the sessions covered by this harvest pass; **Guardian should
confirm PC-1B's filing status before treating P-A as clear to publish.**
