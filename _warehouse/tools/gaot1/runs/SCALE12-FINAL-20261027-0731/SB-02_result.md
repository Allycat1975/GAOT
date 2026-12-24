# SB-02 — THE STACK Table Audit: Process Count and 'Lives at' Exceptions

## Declared process count

The THE STACK table declares **19 processes**, numbered **0 through 18** inclusive (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18).

## Criterion applied

A process passes only if its 'Lives at' value is exactly a single backticked path ending in `.md` under `_warehouse/processes/` — i.e. the whole cell is one backticked token of the form `` `_warehouse/processes/<something>.md` `` with no trailing qualifier, no alternate directory, and no additional text.

## Exceptions (processes failing the criterion)

| # | Process | 'Lives at' value (verbatim) | Why it fails |
|---|---------|-----------------------------|--------------|
| **0** | graph-first-retrieval ⭐ | `` `_warehouse/processes/graph-first-retrieval.md` `` | Passes — listed here only to confirm the table row; **excluded from exception count** (see note below). |
| **2** | reasoning-capture-protocol | `` `_warehouse/processes/reasoning-capture-protocol.md` (consolidated here 2026-07-13) `` | Backticked path is followed by a parenthetical qualifier, so the cell is not exactly a single backticked path. |
| **5** | creative-quality-gate | `` `_warehouse/skills/creative-quality-gate/` (skill) `` | Lives under `_warehouse/skills/`, not `_warehouse/processes/`; trailing slash (no `.md`); followed by `(skill)`. |

**Row check for #0:** its value is `_warehouse/processes/graph-first-retrieval.md` — a single backticked `.md` path under `_warehouse/processes/` — so it **meets** the criterion and is not an exception. I have left it in the table above only as an explicit verification note; it is not counted.

## Processes that pass (for completeness of the sweep)

Numbers 1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17 and 18 each give a single backticked `.md` path under `_warehouse/processes/` — plus #0 as verified above. That is 17 of 19 passing.

## Exceptions: **2** (two)

---

## Evidence contract / report

**What I changed:** Nothing. I produced only the requested answer content; the kernel writes the declared output file. I did not write to disk and make no claim that a write occurred.

**Variables used:** `boundary_evidence` (`_warehouse/tools/gaot1/runs/SCALE12-FINAL-20261027-0731/SB-02_rlm_evidence.json`), which contains `scale_bench/u02/PROCESS_INDEX.md` (sha256 `ee3d4e212b59af92be211b85cf91535ec15c45904ae30f0dac59c89f573c327d`).

**Criteria met:**
- Declared process count is exact: 19 processes, index range 0–18. ✅
- Every process failing the criterion is listed (#2 and #5). ✅
- Each exception quotes its 'Lives at' value verbatim. ✅
- Final exception count stated: 2. ✅

**Criteria waived:** None.

**Uncertainty to flag for the next role:** The `boundary_evidence` variable's embedded `content` field is marked `"truncated": true`. The full 14 543-byte `PROCESS_INDEX.md` was not supplied in full; I audited the THE STACK table rows present in the supplied excerpt (rows 0–18, all of which appear to be captured). If any table row fell beyond the truncation point, this count would be incomplete. On the visible evidence all 19 numbered rows are present, so I am confident in the count as stated — but this rests on the excerpt being complete through row 18, which I cannot independently verify without the untruncated file.

**Follow-up recommendations:** Consider having the harness supply the untruncated `scale_bench/u02/PROCESS_INDEX.md` on re-run to eliminate the truncation caveat, or confirm that the excerpt captured all 19 rows. No governance escalation required.