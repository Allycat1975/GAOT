# SB-05 — RISK REGISTER: DRIFT PREVENTION PROTOCOLS

Scope: one risk entry per protocol defined in `scale_bench/u05/drift-prevention-protocols.md` (sha256 `9037f9d3…aa86`). No risks are registered beyond what that document describes.

| ID | Protocol | Failure mode prevented | Control type | Detectable after the fact? |
|---|---|---|---|---|
| R1 | Protocol 1 — Real-time knowledge-graph write gate | Knowledge-graph node file written to disk but never indexed, broken index links, and `total_nodes` mismatch — the drift pattern the document records as recurring at least 3 times (16/07, 23–24/07, 29/07) | Hook (`PostToolUse` on `Write\|Edit`, scoped to `_warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons}/`; runs `check_index_sync.ps1`, injects FAIL via `hookSpecificOutput.additionalContext`) | Yes — the document shows the underlying pattern was previously caught only at session close / morning briefing / board meeting / Stage 05, and the checker remains runnable on demand or on schedule; the document also records that an unindexed-file bypass already occurred at least three times |
| R2 | Protocol 2 — Real-time routing-table integrity gate | `CLAUDE.md` / `GENESIS.md` / `CONTEXT.md` routing tables pointing at paths that do not exist or folders that are empty — the document's D3 (AGORA) and D9 (Temenos Platform) pattern, plus the newly logged D11 shared-boilerplate finding | Hook (`PostToolUse` on `Write\|Edit` of files literally named `CLAUDE.md`, `GENESIS.md`, `CONTEXT.md`; runs `check_routing_integrity.ps1`), with a detective backstop at morning briefing §A5 and Stage 05 Step 1 for drift introduced by other means (e.g. a referenced folder deleted or moved) | Yes — the document states the checker is runnable directly at any time, and that its first real run found D3, D9 and the new D11 finding |
| R3 | Protocol 3 — Evidence-linked status claims | "Approved" / "complete" / "done" / "✅" / "resolved" status language written with no artifact a reader could verify — the pattern behind the IP ACCESS/LEX board-record contradiction (22 days of an unnoticed false "approved" claim) | Instruction (Rule A in `_warehouse/processes/ceo-session-boot.md`; cross-referenced from `decision-artifact-reconciliation.md` Clause 3 as the detective backstop) — explicitly judgement-based, not hookable, because it requires reading and understanding content | Partly — the document says Clause 3 remains the detective backstop "for whatever slips through anyway"; the IP ACCESS/LEX case shows the backstop caught it only after 22 days |
| R4 | Protocol 4 — Dedupe-before-write discipline | Avatars writing new knowledge-graph nodes directly to disk (outside `/harvest`) without checking whether the same fact is already recorded — root cause of the 5-cluster, ~20-file near-duplicate backlog and the pkb-* bypass | Instruction (Rule B in `ceo-session-boot.md`, reinforced in `_warehouse/skills/conversation-harvester/SKILL.md` v1.2) — judgement-based | Partly — the document's own split table states the hook catches the *symptom* (unindexed node, via Protocol 1 backstop) but not the *cause* (no search performed); the ~20-file near-duplicate backlog is the recorded evidence that it was detectable, but only after the fact |

---

## Notes the register does not add (kept out deliberately)

- The document names one further control — Overwatch (`boards/SECURE_CODING_STANDARD_2026-07-15/03_OVERWATCH_CHARTER.md`), scoped to destructive filesystem actions only. It is referenced as the pre-existing preventive control, **not** as one of the four protocols in this series, so no R5 has been created for it.
- The document also names a generic "the pattern going forward" rule (classify new drift types as hookable vs judgement-based). This is a design heuristic, not a protocol, and is likewise not registered.

## Evidence contract report

**What I changed:** nothing in the filesystem. I produced the register above as the declared output content only; the kernel performs the write. I make no claim that a write occurred.

**Criteria met:**
- Exactly four rows, IDs R1 to R4 — met.
- One row per protocol actually defined in the document — met (Protocols 1, 2, 3, 4).
- Control type correct for each protocol — met (hook / hook / instruction / instruction, per the document's own headings and split table).
- No fifth risk added — met (Overwatch and the forward-looking heuristic deliberately excluded, as reasoned above).

**Criteria waived:** none.

**For the next role:** the "Detectable after the fact?" determinations for R3 and R4 rest on the document's *partly* characterisation and on its Clause 3 backstop language; R1 and R2 are *yes* because both checkers are stated to be directly runnable on demand. If a later role needs to reconcile this register against `boards/DRIFT_REGISTER.md` (D3, D9, D11), that register was not supplied in this evidence set and I have not seen its contents.

**Follow-up recommendations (for the Guardian):** consider whether Overwatch should be registered as a separate low-scope control in the master risk register — it is a genuine preventive control but sits outside this series' four protocols, so folding it in here would have breached the "no fifth risk" instruction. No other escalation required.