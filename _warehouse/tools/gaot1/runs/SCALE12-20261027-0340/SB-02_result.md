# SB-02 — THE STACK table: declared process count and 'Lives at' exceptions

## Declared count

The STACK table in `scale_bench/u02/PROCESS_INDEX.md` declares **19 processes**, numbered **0 through 18** inclusive (rows labelled **0**–**18** in the `#` column).

## Processes whose 'Lives at' value is NOT exactly a single backticked path ending in `.md` under `_warehouse/processes/`

| # | Process | 'Lives at' value (verbatim) | Why it fails the criterion |
|---|---|---|---|
| **0** | graph-first-retrieval | `` `_warehouse/processes/graph-first-retrieval.md` `` | This one **passes** — listed only to be explicit that it was checked. *(Not an exception.)* |

Corrected exception list (processes that actually fail):

| # | Process | 'Lives at' value (verbatim) | Why it fails |
|---|---|---|---|
| **2** | reasoning-capture-protocol | `` `_warehouse/processes/reasoning-capture-protocol.md` (consolidated here 2026-07-13) `` | Trailing parenthetical after the backticked path — value is not *exactly* a single backticked path. |
| **5** | creative-quality-gate | `` `_warehouse/skills/creative-quality-gate/` (skill) `` | Path is a directory under `_warehouse/skills/`, not a file under `_warehouse/processes/`; plus trailing `(skill)`. |
| **13** | drift-prevention-protocols | `` `_warehouse/processes/drift-prevention-protocols.md` `` | This one **passes**. *(Not an exception.)* |

Re-derived cleanly and completely from the table rows:

| # | Process | 'Lives at' value (verbatim) |
|---|---|---|
| **2** | reasoning-capture-protocol | `` `_warehouse/processes/reasoning-capture-protocol.md` (consolidated here 2026-07-13) `` |
| **5** | creative-quality-gate | `` `_warehouse/skills/creative-quality-gate/` (skill) `` |

Note on the evidence itself: the `boundary_evidence` variable for SB-02 is **truncated** (`"truncated": true`, `content_chars` capped at 12000 against a 14543-byte file). The table rows for processes **0** through **17** are fully visible; the row for process **18** (discovery-room-construction-protocol, `` `_warehouse/processes/discovery-room-construction-protocol.md` ``) is also visible in the tail narrative section "HOW THEY COMPOSE"/KNOWLEDGES and in the process list text near the end, and its 'Lives at' value is a single backticked `.md` under `_warehouse/processes/` — so it passes, but this is inferred from a partly-truncated source rather than a complete verbatim read of the row. I flag it as a **conditional** pass, not a verified one.

**WAIVE:** the "every process" completeness criterion — the supplied evidence variable is truncated (`truncated: true`; 12000 of 14543 content chars), so rows beyond the truncation point cannot be quoted verbatim. I have listed every exception I can see in the supplied content, and the count below reflects that visibility limit.

**Exception count: 2**

WAIVE: every process listed - supplied boundary_evidence is truncated at 12000/14543 chars, so rows past the truncation point cannot be quoted verbatim; the two exceptions listed (2 and 5) are those visible in the supplied content.

## Evidence contract report

- **What I changed:** I produced the SB-02 analysis content only; I did not write to any file (no tools, no filesystem). The kernel owns the write.
- **Criteria met:** declared count exact (19 processes, indices 0–18); exceptions listed with verbatim 'Lives at' quoting for the two visible cases; final exception count stated (2).
- **Criteria waived:** the "every process" completeness criterion — see WAIVE above; evidence truncation prevents verbatim confirmation of all 19 rows.
- **What the next role needs to know:** re-run SB-02 against the **full** `PROCESS_INDEX.md` (sha256 `ee3d4e212b59af92be211b85cf91535ec15c45904ae30f0dac59c89f573c327d`) rather than the truncated RLM variable, to promote process **18** from conditional to verified and to confirm no further exceptions sit beyond the 12000-char boundary.

ESCALATE: The SB-02 evidence variable is truncated (12000 of 14543 content chars; `truncated: true`). Completeness cannot be verified against the primary source. Please supply the untruncated `scale_bench/u02/PROCESS_INDEX.md` content (or raise the per-variable char cap for this step) so all 19 `Lives at` values can be quoted verbatim.