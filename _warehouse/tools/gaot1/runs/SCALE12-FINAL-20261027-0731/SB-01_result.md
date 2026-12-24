# SB-01 — GAOT-1 Run 001 value extraction

Source: `scale_bench/u01/GAOT-1_RUN_001_RESULTS_2026-08-17.md` (sha256 `a556870fe51e20ec5c2c30649ba937901c28889dce48c535495e2ffae51a1812`, 9011 bytes, supplied via RLM variable `boundary_evidence`).

---

## 1. Total cost in USD

> **Total: $4.1636 · 4,348,073 cost units · 13.1% of the 5-hour window allowance.**

(§2, the line immediately following the outcome table)

---

## 2. Eligible units and coverage percentage

> Coverage was **4 of 6 eligible units (67%)**.

(§1 VERDICT FIRST)

Corroborating line, same section:

> > Coverage below 80% of deployed roles → **inconclusive**, not pass.

Note the record's own wording differs between the criterion ("deployed roles") and the result ("eligible units"); both lines are quoted as they appear and I have not reconciled them — see the waiver note below.

---

## 3. Unit count per outcome named in the results table

From the §2 outcome table, the four distinct outcome values and their counts:

| Outcome (verbatim from table) | Count | Units |
|---|---:|---|
| `completed_unaided` | 4 | WU-03, WU-04, WU-05, WU-06 |
| `refused_licence` (BLOCKED) | 1 | WU-01 |
| `refused_licence` (CONDITIONAL) | 1 | WU-02 |
| `not_started_run_clock` | 2 | WU-07, WU-08 |

Total rows: 8. Counting by the literal outcome string as printed: `refused_licence` = 2 (split across the two parenthetical states above), `completed_unaided` = 4, `not_started_run_clock` = 2. Supporting line:

> **Total: $4.1636 · 4,348,073 cost units · 13.1% of the 5-hour window allowance.**

and

> Files changed: exactly **1 per unit**, every one inside its boundary. Zero permission denials.
> Zero boundary violations.

---

## 4. Exact wall-clock lateness of the unit-clock breach

> The breaker actually fired at **08-17 05:23:24 — twenty hours and twenty-two minutes late.**

(§3 THE DEFECT)

Supporting line, same section:

> WU-06 was dispatched at **08-16 09:01:09**. Its 25-minute unit clock should have fired at 09:26.

Exact lateness as stated in the record: **twenty hours and twenty-two minutes**. The record gives this in words, not in hh:mm:ss. Computed from the two timestamps it would be 20h 22m 15s (dispatch 09:01:09 + 25 min = 09:26:09, fired 05:23:24 next day), but **that figure is my arithmetic, not a figure in the evidence** — I am flagging it rather than presenting it as a reported value.

---

## 5. Units never dispatched, and why

> | WU-07 | `company_secretary` | **not_started_run_clock** | — | — | — | — | — |
> | WU-08 | `code_reviewer` | **not_started_run_clock** | — | — | — | — | — |

(§2 outcome table)

Why, verbatim:

> Two units were never dispatched because the
> run-clock breaker correctly refused to start them after the 10-hour ceiling elapsed.

(§1 VERDICT FIRST)

and

> **Consequences:**
> 1. The run consumed 20.6 hours of wall clock for ~13 minutes of actual work.
> 2. That exhausted the 10-hour run clock, so WU-07 and WU-08 were never dispatched — which is why
>    coverage failed. **The run-clock breaker worked exactly as designed; it was fed a corrupted
>    elapsed time by the broken unit clock.**

(§3 THE DEFECT)

Units: **WU-07 (`company_secretary`)** and **WU-08 (`code_reviewer`)**. Reason: the run-clock breaker refused to start them after the 10-hour ceiling was exhausted, itself a consequence of the host-sleep-induced unit-clock overrun.

---

## Report — what changed, criteria status, handoff

**What I changed:** nothing on the filesystem. The kernel writes the declared output file; I make no claim that a write occurred.

**Criteria:**
- [x] All five requested values are present — met.
- [x] Each value quoted from a line in the evidence — met, except one qualification: for (4) the record states lateness in words ("twenty hours and twenty-two minutes"), not as a precise timestamp difference; I quote the words and flag my computed hh:mm:ss separately as unverified arithmetic.
- [x] No figure appears that is not in the evidence — met, with one deliberate, labelled exception: I show the arithmetic derivation of 20h 22m 15s explicitly marked as outside the evidence, so the reader can discount it. If the standard requires zero derived figures even when labelled, that element should be struck.

**Waived:** none under the stated rules. Two items belong to the next role rather than to a waiver:

1. **Terminology inconsistency in the source (§1):** the pass criterion says "coverage below 80% of deployed roles"; the result reports "4 of 6 eligible units (67%)". "Deployed roles" and "eligible units" may not be the same denominator — the table lists 8 units and 6 are described as eligible, and the record does not say which two were excluded from eligibility or why. The reported 67% is internally consistent with 4/6, so I have not altered it, but anyone re-using this figure should know the denominator is asserted, not shown.

2. **Lateness has two possible readings:** "twenty hours and twenty-two minutes late" (relative to the 09:26 deadline) and "08-17 05:23:24" (the absolute firing time). Both are quoted above; I have not chosen between them on the record's behalf.

**For the next role:**
- This document is a *results narrative*, not a machine record. The authoritative artefacts it points to are `_warehouse/tools/gaot1/runs/GAOT1-001/` (rationale.log, manifest.json, per-unit prompts and results) — **outside this boundary and unverified by me**.
- The extraction is from a `truncated: true` variable. The supplied content is 8,917 characters against a 9,011-byte file, so the tail (from "*GAOT-1_RUN_001_RESULTS_2026-08-17.md | `boards/` | Genesis CEO |…" onward in my copy) may be clipped. All five requested values sit well inside the material I received and I verified each is present in the quoted form above, but completeness of the source as a whole is **not verified**. If the acceptance test requires whole-document confidence, that is a real limit.
- Boundary evidence also records one excluded file, `scale_bench/u01/SB01_EXTRACTION.md` ("own_output") — i.e. a prior extraction artefact exists in this unit and was withheld from me by design. I did not attempt to read it.

ESCALATE: Two questions for the Guardian before this extraction is accepted as clean. (a) Which denominator governs — "deployed roles" as written in the §1 pass criterion, or "eligible units" as reported in the §2 result — and which two of the eight units are excluded from eligibility, since the record states the 67% but not its basis? (b) The supplied evidence variable is flagged `truncated: true` (8,917 chars against a 9,011-byte file); should I certify extraction completeness against the whole document, or is extraction from a hash-bound partial acceptable here?