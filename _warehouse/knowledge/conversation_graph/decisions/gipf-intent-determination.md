---
name: gipf-intent-determination
type: decision
tags: [gipf, intent, human-in-the-loop, authority, critical]
relevance: [ceo_genesis_holdings, ceo_myci, security_auditor]
strength: 10
date: 2026-11-03
source: Guardian, 2026-11-03 — "we MUST be certain of the INTENT … there is interaction between human and AI on the determining of the INTENT"
workspace: GIPF
status: active
related: [[gipf-lifecycle-control-plane]], [[gipf-mycelium-canonical-plane]]
---

# Ruling — intent determination is a human/AI exchange, and it is the critical control

The Guardian's instruction: the intent is the feature everything else is derivative of, so the
system must be *certain* of it, and certainty comes from an exchange — not a text box.

## The contract

1. **The human's words are preserved verbatim.** `original_expression` is never edited or
   normalised. The interpretation is a separate field, and both are shown side by side.
2. **The AI proposes; it never approves.** A model may draft the structured intent, name the
   ambiguities, and ask questions. It may not approve, lock, or mark a finding resolved.
3. **Every ambiguity is explicit and settled before lock.** Each finding is either resolved with the
   human's correction, or accepted with a stated rationale. An unresolved finding blocks `lock()`
   — the code already enforces this; the UI must make it a conversation rather than an error.
4. **Success is measurable or has an assessment method.** A criterion with neither is a finding,
   not a pass.
5. **The lock records the human.** `approved_by`, `approved_at` and the content digest bound to the
   exact version the human read. Acceptance is a `verdict` object by a human principal, distinct
   from any AI opinion.
6. **The AI's reading is never authoritative.** If the model is unavailable, intake falls back to
   manual entry and says so. Nothing is inferred from silence.

## Why this is the control, not a nicety

Every later gate evaluates against the intent. A wrong intent silently approves the wrong build,
and a later "PASS" then certifies work nobody asked for. The exchange exists so that the one
irreducibly human act — saying what is actually wanted — cannot be delegated to a model that is
merely plausible.

## Consequence for the product

Intent intake is a workspace with a loop (express → interpret → challenge → correct → confirm →
lock), not a create form. The verdict is its mirror at the other end: the human accepts or rejects
what was actually produced against what was actually meant.
