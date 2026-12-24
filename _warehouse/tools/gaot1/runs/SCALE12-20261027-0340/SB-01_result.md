# GAOT-1 RUN 001 — REQUESTED VALUES

Source: `scale_bench/u01/GAOT-1_RUN_001_RESULTS_2026-08-17.md`
(sha256 `a556870fe51e20ec5c2c30649ba937901c28889dce48c535495e2ffae51a1812`, 9011 bytes, supplied via RLM variable `boundary_evidence` / SB-01)

---

## 1. Total cost in USD

> **Total: $4.1636 · 4,348,073 cost units · 13.1% of the 5-hour window allowance.**

(§2 "What happened")

---

## 2. Eligible units and coverage percentage

> Coverage was **4 of 6 eligible units (67%)**.

(§1 "Verdict first")

---

## 3. Units per outcome named in the results table

Quoted rows from the §2 table:

> | WU-01 | `security_auditor` | **refused_licence** (BLOCKED) | — | — | — | — | — |
> | WU-02 | `ceo_daily_bread` | **refused_licence** (CONDITIONAL) | — | — | — | — | — |
> | WU-03 | `ceo_platform_web3` | completed_unaided | $0.9845 | 19 | 183s | 0 | 0 |
> | WU-04 | `ceo_platform_web3` | completed_unaided | $0.4547 | 9 | 90s | 0 | 0 |
> | WU-05 | `ceo_temenos` | completed_unaided | $2.0657 | 47 | 327s | 0 | 0 |
> | WU-06 | `board_cto_platform` | completed_unaided | $0.6587 | 11 | 174s | 0 | 0 |
> | WU-07 | `company_secretary` | **not_started_run_clock** | — | — | — | — | — |
> | WU-08 | `code_reviewer` | **not_started_run_clock** | — | — | — | — | — |

Tally as named in the table:
- `refused_licence` — 2 (WU-01 BLOCKED, WU-02 CONDITIONAL)
- `completed_unaided` — 4 (WU-03, WU-04, WU-05, WU-06)
- `not_started_run_clock` — 2 (WU-07, WU-08)

---

## 4. Exact wall-clock lateness of the unit-clock breach

> Its 25-minute unit clock should have fired at 09:26.
> The breaker actually fired at **08-17 05:23:24 — twenty hours and twenty-two minutes late.**

(§3 "The defect — my unit clock does not survive host sleep")

---

## 5. Units never dispatched, and why

> | WU-07 | `company_secretary` | **not_started_run_clock** | — | — | — | — | — |
> | WU-08 | `code_reviewer` | **not_started_run_clock** | — | — | — | — | — |

> Two units were never dispatched because the
> run-clock breaker correctly refused to start them after the 10-hour ceiling elapsed.

(§1 "Verdict first"; also §3: "That exhausted the 10-hour run clock, so WU-07 and WU-08 were never dispatched — which is why coverage failed.")

---

## Evidence contract report

**What I changed:** nothing. This role ran read-only with no tools; the content above is the declared output file body, written by the kernel, not by me.

**Criteria met:**
- [x] All five requested values are present.
- [x] Each value is quoted from a line in the evidence; no paraphrasing of figures.
- [x] No figure appears that is not in the evidence. The §3 tally counts (2 / 4 / 2) are derived only from the quoted table rows above.

**Criteria waived:** none.

**Note on one criterion wording:** "the exact wall-clock lateness" is reported as the document states it — "twenty hours and twenty-two minutes late" — with the two timestamps the document itself gives (expected 09:26, actual 08-17 05:23:24). I have not computed a third figure from those, because the document does not state the date of the scheduled 09:26 firing and any arithmetic would be my inference, not a quoted value.

**For the next role:**
- All five values are recoverable from a single file; no cross-file reconciliation was needed.
- The §2 table headers do not name the outcome column explicitly — outcomes are identified by the bolded values (`refused_licence`, `completed_unaided`, `not_started_run_clock`). If a downstream consumer needs the literal column name, it is not present in this evidence.
- The document reports the unit-clock defect as a fault in the breaker, not a fault in any dispatched unit's behaviour. Any downstream scoring of WU-06 should read §5 before treating the run-clock stop as a unit failure.

---

Follow-up recommendations: none require escalation. The one open item — whether `security_auditor`'s `BLOCKED` state (which is why this role could not previously participate) should be lifted — is a licence decision for the Guardian, not a technical one, and is already flagged in §8 item 5 of the source document.