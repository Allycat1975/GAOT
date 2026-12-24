---
name: souk-f1-f2-settlement-fix-verified
type: decision
tags: [souk, deallock, settlement, trust-score, verification, jake-van-clief]
relevance: [ceo-agora-protocol, security-auditor, senior-developer]
strength: 9
date: 2026-08-08
source-session: a7c31b88
workspace: agora
status: resolved
related: [[souk-f1-auth-and-f5-settlement-shipped]], [[souk-stride-audit-plumbing-vs-economics]]
---

# SOUK F1/F2 Settlement Score-Corruption Fix — Landed and Independently Verified

## What was wrong
`resolve_deallock()` in `C:\Users\Laurien\theSOUK\agora\ledger\deallock.py` double-called
`record_trade_outcome` on every defaulted trade. The known half (line 209) duplicated a `False`.
A new defect found this pass (line 222) was worse: `compute_veracity_update` already records
`completed=True` internally for the innocent party, then the explicit call in `deallock.py`
immediately overwrote it with `completed=False` — corrupting the innocent party's trust score on
every default.

## Fix
Both explicit `record_trade_outcome` calls in `resolve_deallock()` were removed —
`compute_veracity_update` already records the correct outcome internally for both fault types
(`False` for AGENT_FAULT at trusti.py:312, `True` for the innocent party at trusti.py:328).

## Verification
Two independent passes, not just the original fix author:
- **Pass 1 (correctness):** read the trust core directly, confirmed exactly one outcome recorded
  per party across all four branches (never zero, never two). Verdict: CONFIRMED-CORRECT.
- **Pass 2 (adversarial):** 11 hand-built scenarios — multi-party/multi-default rings, tie-broken
  deadlines, 2-party minimum, `ts is None` paths, goodwill-credit fidelity. Verdict:
  NO-DEFECT-FOUND.
- 5 dependency-free regression tests pin both fixes; sanity check confirms they genuinely catch
  the bug (old code: innocent-party rate 0.50/corrupted; fixed code: 1.0/credited). Full 560-test
  suite green (one unrelated `WinError 5` pytest temp-dir permission error, not related to this
  change).

## External review
**Jake van Clief** locked in as independent reviewer (Guardian's pick). A self-contained review
pack was built at `boards/SOUK_F1_F2_INDEPENDENT_REVIEW_PACK_2026-08-06.md` — gives him the bug,
the exact diff, five things to check himself, and how to reproduce the 560-test result, so he
verifies without taking anything on trust. Reviewer suitability caveat: his background is
Marine Corps Avionics & Cryptographic Technician (COMSEC equipment operation/keying on F-35/F-18),
not cryptanalysis or security-software auditing — see `boards/SOUK_REVIEWER_SUITABILITY_ASSESSMENT_2026-08-06.md`
and [[reference_jake_van_clief_reviewer]] (holding memory) for the full correction.
