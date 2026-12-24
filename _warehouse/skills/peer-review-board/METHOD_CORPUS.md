# PRB METHOD CORPUS
## How a Peer Review Board run is actually prepared and dispatched — steps, thinking, and the judgement calls
### Instance 001: P00 Round 6 + P-A Round 5 FINAL, 2026-07-20 | Guardian-commissioned as training corpus

**Purpose.** The rubric tells a reviewer *how to score*. This file tells the PRB agent *how to get to
the point of scoring safely* — the preparation discipline. Instance 001 is included in full because
its most valuable lesson occurred **before any review began**.

---

## THE HEADLINE LESSON (Instance 001)

> **Verify the artifact before you review it. A review is only as valid as the provenance of the
> thing reviewed.**

We were one step from running a "final certification" on a manuscript that was **five review rounds
stale and still contained a Fatal arithmetic error the PRB had already certified as fixed.** Had that
run completed, the Board would have issued a PASS on a document that, if uploaded, ships the exact
error we caught in Round 4. **A false certification is worse than no certification** — it converts an
open, tracked risk into a closed, untracked one.

**Generalised rule for the PRB agent:** *Never accept "the paper" as a given. Establish which file is
the certified artifact, and prove it, before scoring anything.*

---

## THE METHOD — seven steps, in order

### Step 0 · Query the knowledge graph first (Process 0)
Before asserting anything about a paper's status, run:
```
grep -rli "<paper-id>" _warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons} _beads/
```
**Why:** in Instance 001 this immediately revealed (a) P00 was already through **Round 5**, so this was
Round 6, not a first pass, and (b) a prior "final Fable review" already existed (8.7/10 PASS). Without
this, the Board would have duplicated a completed review and reported it as new.
*Precedence: Guardian's word > resolved graph node > primary artifact > planning doc > inference.*

### Step 1 · Load the standard before the paper
Read `REVIEW_RUBRIC.md` (5 dimensions + weights + thresholds + Fatal taxonomy), `REVIEW_PROTOCOL.md`
(round structure), `REVIEWER_PERSONAS.md` (the 6 adversarial streams).
**Why:** a reviewer who reads the paper first anchors on its framing and then rationalises a score.
Load the measuring instrument before the thing measured.

### Step 2 · Read the prior rounds — to avoid re-litigating, not to agree
Extract the enumerated fix list from each prior round (e.g. R4-P00-1 Theorem O3; R4-PA-2 orphan refs).
**Two distinct jobs:** (i) do **not** re-raise settled findings — that wastes the round and erodes
author trust; (ii) **do** independently verify each claimed fix is actually present in the artifact.
*A fix recorded as applied is a claim, not a fact.*

### Step 3 · Establish artifact provenance ⭐ (the step that saved Instance 001)
For every candidate file, ask: **is this the certified version?** Identify 2–4 **discriminating
markers** — values that changed in a known round — and grep for them.
Instance 001 markers (post-Round-5 certified state):

| Marker | Certified | Stale |
|---|---|---|
| Theorem O3 bias bound | `0.35` | `0.64` |
| Manipulation leverage | `0.087` | `0.16` |
| Test count | `508` | `439` |

Result: **both** surviving `.tex` files failed all three; the **PDF passed all three with zero
instances of any stale value.** Provenance established: the PDF is ground truth, the source is not.
**Never assume the newest file, the biggest file, or the one named `final` is the certified one.**

### Step 4 · Verify against the primary source, never the status doc
The board document *said* the `.tex` was stale. That was checked directly (`grep -nE "0\.64|0\.16"`),
found at lines 455/461/57, and only then asserted.
**Why:** status docs go stale fastest and are the usual cause of re-asserting resolved things.

### Step 5 · Check context before raising a flag (false-positive discipline)
P-A initially looked to carry an unfixed R4 residue: `~40%` still present when R4-PA-1 required
`~42%`. Reading the surrounding lines showed **three semantically distinct quantities**: NC v1.0's
explanatory power (`~42%`, correct in both places) and a *component's contribution to v2.0* (`~40%`,
legitimately different).
**Rule:** a grep hit is a *candidate* flag. Read the sentence before raising it. **A false Fatal flag
costs the Board more credibility than a missed minor one** — it teaches authors to discount the Board.

### Step 6 · If the job has changed, stop and surface it
Steps 0–4 revealed the requested job ("final PRB on P00") was not the useful job (the gate was
**source reconstruction**, not review quality). This was surfaced to the Guardian with the evidence and
a proposed corrected scope **before** spending the reviewer run.
**Rule (Critical Rule 4):** surface decisions, don't resolve them. A reviewer who silently redefines
its own mandate is not reviewable.

### Step 7 · Dispatch with everything, and demand reasoning
The reviewer brief must carry: the standard, the prior rounds, the **verified** artifact paths with
their provenance status, the known defects, the governance constraints, and an explicit instruction to
capture reasoning (`reasoning-capture-protocol`) and calibration (*proven / analogical / assumption*).
**Why:** an unreasoned verdict cannot be audited, improved, or trusted at the next round.

---

## JUDGEMENT CALLS MADE IN INSTANCE 001 (recorded for calibration)

| Call | Reasoning | Calibration |
|---|---|---|
| Read "both" as **P00 + P-A**, not PC1B-the-patent | PRB is the *paper* gate; PC1B is a patent draft. Stated the assumption openly so it was cheap to correct, and folded the PC1B question into P-A's review as an IP-exposure item — covering both readings. | assumption, declared |
| Did **not** re-run P00's Round 5 as asked | It already ran (Fable, 8.7 PASS). Repeating it produces a redundant opinion while the real blocker goes untouched. | proven (review file on disk) |
| Made the **reconstruction delta** the primary P00 deliverable | We hold certified output but not certified source; the delta is the only artifact that converts a certified PDF into a submittable source. | proven |
| Treated the certified PDF as ground truth | Verified by three independent discriminating markers with zero stale-value contamination. | proven |
| Did not assert arXiv's PDF-vs-LaTeX submission policy | Would have been an unverified external claim; flagged as a question to check instead. | correctly withheld |

---

## ANTI-PATTERNS (do not do these)
1. **Reviewing the file you were handed** without establishing provenance.
2. **Trusting a fix list** because a prior round says the fix was applied.
3. **Raising a flag from a grep hit** without reading the surrounding sentence.
4. **Silently expanding or narrowing the mandate** when the job turns out different.
5. **Scoring before loading the rubric.**
6. **Reporting "not found" as "does not exist"** — say where you looked and what would settle it.

---
*METHOD_CORPUS.md | Genesis PRB | Instance 001 recorded 2026-07-20 at Guardian request*
*Append one section per PRB run. The corpus is the Board's memory of how it thinks, not just what it concluded.*
