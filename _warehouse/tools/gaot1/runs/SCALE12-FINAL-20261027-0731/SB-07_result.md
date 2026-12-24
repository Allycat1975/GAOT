# PRE-CLOSE CHECKLIST — Decision–Artifact Reconciliation Protocol

Source: `scale_bench/u07/decision-artifact-reconciliation.md` (sha256 357c2912934f637a0ded562881dad66b7e192066fc179f15e927903fa6f99443)

Note: the supplied evidence is marked `"truncated": true`, but the visible content contains the full clause set (1–3), the full reconciliation definition (1–3), enforcement block, and closing text. All items below are drawn only from visible text.

## Numbered clauses

- [ ] 1. Clause 1 — Every approval creates a tracked stub within 24 hours (matter file, bead, KG node, or task entry, carrying status `stub` until worked); an approval with no artifact after 24h is drift and is flagged under Clause 3.
- [ ] 2. Clause 2 — Every production session reconciles its real output (video, experiment, code, filing, deck) into a status doc (relevant CONTEXT.md / status brief / KG node) before session close, not left as raw files on disk.
- [ ] 3. Clause 3 — The daily contradiction scan is mandatory to close, not just to report: each listed contradiction must be closed or explicitly deferred with a reason.
- [ ] 4. Clause 3 preventive counterpart — Any "approved" / "complete" / "done" / "✅" / "resolved" status must carry a concrete, verifiable artifact pointer in the same edit, or be written honestly as "approved in principle, artifact pending" (per `_warehouse/processes/ceo-session-boot.md` Rule A).

## Conditions for an output to count as "reconciled" (all three must hold)

- [ ] 5. The board/decision record references it.
- [ ] 6. A filesystem artifact exists (matter, memo, code, status doc) matching that record.
- [ ] 7. The status doc (company CONTEXT.md or holding briefing) reflects the current real state.
- [ ] 8. If any one of conditions 5–7 is missing → status `drift`, with an owner and a due date.

TOTAL: 8

---

**Report**

- **What I changed:** Nothing in the evidence; this is a fresh checklist derived only from `scale_bench/u07/decision-artifact-reconciliation.md`. The excluded `SB07_CLOSE_CHECKLIST.md` (own_output) was correctly out of scope.
- **Criteria met:** One checkbox per clause (items 1–3 plus the Clause 3 preventive counterpart, item 4) and per reconciliation condition (items 5–7, plus item 8 as the protocol's own "if any one missing" rule); all numbered; all `- [ ]`; TOTAL line present; nothing added beyond protocol text.
- **Waived:** None.
- **Notes for the next role:** (a) The Clause 3 preventive counterpart is stated in the protocol as part of Clause 3, so it is carried as item 4 rather than omitted; (b) item 8 is the protocol's own consequence rule for a failed reconciliation condition and is included because it is stated text, not inference; (c) the evidence JSON is marked `truncated: true` — I verified against the visible clause/condition/enforcement text only and did not assume any omitted content; if the kernel intended additional clauses beyond the visible text, that would be a scope question, not a content gap in what is shown.

ESCALATE: Confirm whether the evidence truncation (`"truncated": true`) hides any clause or reconciliation condition beyond Clauses 1–3 and conditions 1–3, so the TOTAL of 8 can be certified complete against the full protocol.