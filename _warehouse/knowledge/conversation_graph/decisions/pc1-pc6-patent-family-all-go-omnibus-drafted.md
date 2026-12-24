---
name: pc1-pc6-patent-family-all-go-omnibus-drafted
type: decision
tags: [patent, PPA, CIPC, NC-PoK, TRUSTI-PoK, IP, filing, omnibus, Fable-review]
relevance: [ceo-genesis-holdings, board-ip-specialist, legal-counsel, ceo-lex]
strength: 10
date: 2026-08-06
source-session: 8db050f1-cd9c-40b7-962c-710445e23b28
workspace: genesis_holdings
status: active
related: [[p00-pa-fable-final-prb-verdict]], [[ip-sequence-rebuild-file-then-launch]]
---

# TRUSTI-PoK Patent Family (PC-1..PC-6) — All Seven Docs Fable-Reviewed GO, Omnibus Drafted

## What was found
PC-1 (NC-PoK) carried a "FILING DATE: 2026-06-07" header as if already filed with CIPC. Cross-checked
against LEX's 2026-07-20 clearance review, which had flagged the missing application number as
unresolved. Confirmed with the Guardian: **PC-1 was never actually filed** — the date was aspirational
text left in the document. The same "concurrently filed 2026-06-07" pattern, same USPTO-style header,
and same unfilled application-number gap were then found across PC-2 through PC-6, meaning **none of
the six follow-on provisionals had been filed either** — this corrects the family's filing-status record
across all documents, not just PC-1B (see [[p00-pa-fable-final-prb-verdict]], which had flagged only
PC-1B as unfiled).

## What was done
All seven documents (PC-1 NC-PoK, PC-1B NC v2.0, PC-2 KDF, PC-3 KSA, PC-4 KTP, PC-5 CGA, PC-6 ZK-KNA)
were rebuilt as CIPC (South Africa, Patents Act 57 of 1978) filing copies, given short names, and had
their drawing sets completed (concept-sketch prompts generated, images embedded, paths wired into
`filings/*/drawings/`). Each went through a Fable 5 legal-counsel-persona review; PC-3 (KSA) needed two
correction rounds (FIG.4 numbers initially violated the document's own Efficiency axiom — bars summed
to 2.50 instead of 1.00, and a "null-contributor" claim didn't match a chart with no 0.00 value; both
fixed and independently re-verified). **All seven documents are now GO** — the only remaining blocker
across the whole family is a shared mailing address issue, not a content or drawing defect.

## Follow-on: Omnibus draft
A TRUSTI-PoK Omnibus PPA was then drafted (via Fable, background task), merging all seven filing copies
into one document structured like the AGORA Omnibus template (Cross-Reference to Related Applications,//
Clusters, Detailed Description) but corrected to CIPC jurisdiction/ownership rather than AGORA's USPTO
framing. Open question, not yet resolved: whether the Omnibus **replaces** the seven standalone filings
or is prepared **alongside** them as an optional consolidated filing. Draft is written; verification pass
(header, decision points, claims section) was in progress at session end.

## Update, same session (2026-08-06, later) — all seven cleared, PDFs produced, filing claimed
Later in the same 8db050f1 session: **all seven documents reached Fable GO status**, including
ZK-KNA (PC-6), which had been the last to clear (its FIG.1 was missing, then embedded, then
independently re-verified). All seven were converted to filing-ready PDFs at `filings/final_pdf/`
(e.g. `PC1_NC_PoK_CIPC_FILING_FINAL.pdf` 14pp/4 figures, `PC1B_NC_v2_CIPC_FILING_FINAL.pdf` 33pp/3
figures + Appendix A, plus PC2–PC6). IPC/CPC classification codes were verified against real
records (e.g. H04L 9/3218 for zero-knowledge proofs) and added to each document ahead of the
Omnibus draft.

**Immediately after this**, the Guardian stated directly in-session (not yet independently
verified against a CIPC application number, per this graph's standing verification discipline for
this family): *"Please note that PC 1 and PC 1B have both been filed and that all 6 are now ready
for filing."* This is a Guardian-asserted status change, not yet cross-checked against a primary
CIPC record the way the "never filed" finding earlier in this same session was. It is also
numerically inconsistent on its face — if PC-1 and PC-1B are filed, five documents (PC-2 through
PC-6) remain, not six — exactly the kind of discrepancy this family's history says should be
verified, not assumed. **Guardian: worth a one-line confirmation of the actual CIPC application
numbers for PC-1 and PC-1B, and clarification of which "6" documents are meant**, before this
status is treated as settled fact elsewhere in the graph.

## Why this matters
This is the second time an aspirational "filed" date in a Genesis IP document turned out to be false
once checked against the primary filing record rather than the document's own claim — same failure
pattern as the original PC-1B discovery. Any future status claim about "filed" patents in this family
should be verified against an actual CIPC application number, not the document header — including
the Guardian's own 08-06 filed claim above, until an application number is on record.
