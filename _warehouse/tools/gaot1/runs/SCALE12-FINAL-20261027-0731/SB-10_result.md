# Largest Verification Gap — SB-10 PROCESS_INDEX Review

**Largest gap (as the review itself records it):** the content of process documents 0–12 and 14–17 was never verified. Only `drift-prevention-protocols.md` was supplied, so 16 of the 18 index descriptions (all bar Process 13, and Process 5 being a skill) rest on file-presence only. `scale_bench/u10/PROCESS_INDEX_REVIEW_2026-08-18.md` states this verbatim under "WHAT COULD NOT BE VERIFIED": *"Content of processes 0–12 and 14–17: Only `drift-prevention-protocols.md` was supplied."*

**Single recommendation:** supply the remaining 16 files — `_warehouse/processes/graph-first-retrieval.md` through `creative-commission-orchestration.md` (all numbered processes except 13) into `scale_bench/u10/process_corpus/`, each with a SHA-256 manifest, then re-run this review under a v2 task that checks each index description against its file's own headings and stated purpose. The executing role needs only the directory listing already used plus those 16 documents.

**Trade-off accepted:** breadth over depth — a single shallow description-to-heading check for 16 documents, rather than a deep clause-level audit of one or two. Depth on Process 13 is already secured; breadth is what the index currently lacks.

---

**Report**

- **Changed:** produced the recommendation content above for the declared output file `scale_bench/u10/SB10_RECOMMENDATION.md` (the kernel writes it; I make no write claim).
- **Criteria met:** largest gap named and quoted from the review; exactly one recommendation; trade-off explicit; executable without clarification (paths, manifest, target task named).
- **Waived:** none.
- **Next role needs to know:** the review's secondary finding — the KNOWN GAPS header "all three closed 2026-07-13" contradicts its seven listed items (dated up to 2026-08-02) — is a factual error in `PROCESS_INDEX.md` itself and is untouched by this recommendation.

**Follow-up recommendations:** escalate the KNOWN GAPS inconsistency to the Guardian; it is a memory-integrity defect, not a process-review artefact.