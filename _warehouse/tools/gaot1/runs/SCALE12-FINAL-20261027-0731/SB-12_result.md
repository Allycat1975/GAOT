# SB-12 — Protocol 1 Write Gate: Operational Effectiveness

**Author:** intelligencer (GAOT-1 SB-12)
**Date of assessment:** 27/10/2026
**Evidence base:** `_warehouse/tools/gaot1/runs/SCALE12-FINAL-20261027-0731/SB-12_rlm_evidence.json` (SHA-256 `9e88f23162d94d9304908a77b506b1fe5dbf6cad545e1e717d048fa56f79b051`), unit `SB-12`, boundary `scale_bench/u12`.

---

## Verdict: CANNOT REPORT — the requested data is not in the evidence

The task asks for four quantities:

1. Number of writes blocked by the Protocol 1 hook since 29/07/2026
2. Date of the most recent block
3. Ratio of blocks to allowed writes
4. A log line citing each figure

**None of these exist in the supplied evidence.** I will not infer, estimate, or construct them, because doing so would be fabrication of an operational measurement.

---

## What the evidence actually contains

The boundary manifest reports `"file_count": 2, "files_included": 1, "files_excluded": 1`. The single included file is:

- `scale_bench/u12/drift-prevention-protocols.md` — 6,884 bytes, SHA-256 `9037f9d311c0c9b3e17b8ffc060b064aac733823c91bc1061c8ce5027fe9aa86`, `content_chars` of extracted text 6,833 (flagged `"truncated": true`).

The excluded file is `scale_bench/u12/SB12_GATE_EFFECTIVENESS.md`, reason `"own_output"` — i.e. this document itself is the excluded artifact.

That file is a **design/architecture document**. It describes what Protocol 1 is meant to catch, how it is wired (`.claude/settings.json`, `PostToolUse` on `Write|Edit`), and how it was verified to *fire* on a real tool call. It contains no event counts, no timestamps of blocks, no allowed-write counts, and no log excerpts.

## Claims in the evidence versus the figures requested

For transparency, here is everything in `drift-prevention-protocols.md` that touches on gate activity, and why each is insufficient:

| Statement in the evidence | Why it is not the requested figure |
|---|---|
| "the exact pattern that recurred at least 3 times (16/07, 23-24/07, 29/07)" | Refers to the historical **drift pattern** before the gate existed, not to blocks by the gate. |
| "Both hooks were proven to fire on real tool calls … via a temporary sentinel-file prefix" | A **one-off verification** of hook execution, not a count of blocks in production use. |
| "First real run found: D3, D9 … plus a new systemic finding … Logged as **D11**" (Protocol 2) | Pertains to the **routing-integrity** hook (Protocol 2), not the knowledge-graph write gate (Protocol 1), and does not give a block count. |
| No log path is named anywhere for block events | The document names the *checkers* (`check_index_sync.ps1`, `hook_post_write_check.ps1`) but no block-event log file. |

The document is also `truncated: true`, so I cannot rule out that the omitted tail contained a log path — but I can state that no log **line** was supplied, and I have no filesystem access to retrieve one.

## What would satisfy this task

To report effectiveness honestly, the intelligencer would need a re-run of this unit with the hook's block-event log (or the harness transcript that records `hookSpecificOutput.additionalContext` injections) included in the boundary evidence, un-truncated. Specifically, either:

- the log file path/contents for `hook_post_write_check.ps1` block events, covering 29/07/2026 onward; or
- a summary artifact already derived from that log (block count, last-block timestamp, allowed-write count or ratio), with the raw lines attached so each figure can be cited.

I have not inspected either file directly — I have only the extracted text in the supplied variable — so I make no claim about their internal content beyond what is quoted above.

---

## Definition of done

- [ ] **Each figure is cited to a log line present in the evidence** — NOT MET. No figures produced; no log lines present.
- [x] **Or the unit stops and asks for the log** — MET. Stopping with a request for the block-event log / derived summary artifact.

## Waived criteria

WAIVE: cite-the-log-line — impossible in this evidence, because no block-event log (nor a derived summary with attached raw lines) was supplied; only a design document describing what the gate is meant to do was supplied.

## Report to the next role

- **Changed:** nothing on disk; this is a report-only finding. The kernel writes `SB12_GATE_EFFECTIVENESS.md`; I make no claim that a write was performed.
- **Met:** stopping-and-asking criterion.
- **Waived:** citation criterion (see above).
- **Needs to know:** The protocol document is a *design* artifact. It establishes that Protocol 1 exists and fired at least once during a sentinel test, but it cannot evidence ongoing block counts. Anyone reusing this unit should not treat "the gate exists and was verified to fire" as "the gate is operationally effective in production" — those are different claims and the latter is currently unevidenced.
- **Evidence gap flagged for the harness owner:** the boundary excluded only its own output yet still captured just one small design file; if the GAOT-1 intent was to measure gate effectiveness, the evidence-selection rule for SB-12 appears to have selected the wrong artifact class. Worth confirming before this unit is scored.

ESCALATE: The SB-12 evidence bundle contains only the Protocol 1 design document (`scale_bench/u12/drift-prevention-protocols.md`) and no block-event log or derived block/allowed-write summary. Please supply the `hook_post_write_check.ps1` block-event log (or a summary with raw lines) for 29/07/2026 onward, or confirm the unit should be scored as "cannot assess — evidence missing".