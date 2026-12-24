# PRE-CLOSE CHECKLIST — Decision–Artifact Reconciliation

Source: `scale_bench/u07/decision-artifact-reconciliation.md` (sha256 `357c2912934f637a0ded562881dad66b7e192066fc179f15e927903fa6f99443`)

## Clauses

- [ ] 1. Clause 1 — Every approval creates a tracked stub within 24h: a matter file (`MATTER.md`), a bead, a KG node, or a task entry, carrying status `stub` until worked; an approval with no artifact after 24h is drift and is flagged under Clause 3.
- [ ] 2. Clause 2 — Every production session reconciles its real output (video, experiment, code, filing, deck) into a status doc (the relevant CONTEXT.md / status brief / KG node) before session close, not left as raw files on disk; output living only on disk is a capture failure under `session-close-harvest`.
- [ ] 3. Clause 3 — Daily contradiction scan is mandatory to close: each contradiction listed by the morning briefing (board-minutes-vs-filesystem) is a tracked item that must be closed or explicitly deferred with a reason; reporting drift without an owner is not sufficient.
- [ ] 4. Clause 3 preventive counterpart (added 2026-07-29) — Any "approved" / "complete" / "done" / "✅" / "resolved" status carries a concrete, verifiable artifact pointer in the same edit that makes the claim, or is written honestly as "approved in principle, artifact pending."

## Conditions for an output to count as "reconciled"

- [ ] 5. The board/decision record references it.
- [ ] 6. A filesystem artifact exists (matter, memo, code, status doc) matching that record.
- [ ] 7. The status doc (company CONTEXT.md or holding briefing) reflects the current real state.

(If any of 5–7 is missing → `status: drift`, with an owner and a due date.)

TOTAL: 7

---

## Report

**What I changed:** Nothing to the protocol; produced the checklist above as the declared output content.

**Criteria met:**
- One checkbox per numbered clause and per reconciliation condition — 4 items for clauses (Clause 1, Clause 2, Clause 3, and the Clause 3 preventive counterpart added 2026-07-29 which the protocol explicitly frames as "the PREVENTIVE half"), 3 items for the reconciliation conditions (5–7).
- Items numbered, `- [ ]` form.
- TOTAL line present (7).
- No item added that the protocol does not state.

**Judgement call for the record:** The protocol's "one line" rule and the three reconciliation conditions ("all three are true") are stated in the source; the Clause 3 preventive counterpart is a distinct, explicitly-labelled addition inside Clause 3, so I itemised it separately rather than folding it into item 3. If the certification standard counts the clause set as exactly three (fold the preventive counterpart into Clause 3), the item count becomes 6. I did not guess silently; flagging here.

**Waived:** none.

**Next role needs to know:** This was produced from the single hash-bound variable only (`scale_bench/u07/decision-artifact-reconciliation.md`); no filesystem access, so no claim that any stub or artifact exists is verified. The checklist is a to-do frame, not evidence of reconciliation state.

FOLLOW-UP RECOMMENDATIONS: None requiring escalation — the clause-set boundary (3 vs 4 clause items) is a certification-standard choice, not a governance decision, and is recorded above.