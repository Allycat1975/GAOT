# PROTOCOL — Decision–Artifact Reconciliation (the anti-drift rule)

**Node type:** governance/process · **Status:** ✅ RATIFIED by Guardian 2026-07-04 (MANDATORY, cross-portfolio)
**Guardian directive:** Alastair Finlayson-King (2026-07-04, "align everything and make a rule so this doesn't happen again")
**Scope:** cross-portfolio — every company, every board meeting, every production session
**Related:** [[session-close-harvest]] · `reasoning-capture-protocol.md` · `creative-quality-gate`

---

## THE PROBLEM THIS FIXES

Repeatedly, the **board record and the filesystem drifted apart**, invisibly:
- LEX matters for Partii/ROOT-IV/Archimedes were "approved/briefed" in board minutes (BM4, 2026-06-21) — but **no matter files were ever opened** (only LEXA-001 exists).
- The **$SAP/$IPX classification memo (RB-D6)** was "approved" — but **does not exist anywhere** in LEX.
- Real, substantial **theofrest.digital video production** and the **Conditional Creativity experiments** existed only as **raw files on disk**, invisible to the holding-level audit until a harvest surfaced them — on the single most consequential workstream.
- **AGORA/GENESIS.md still says "TRUSTI"** weeks after the SOUK rebrand was decided.

Each is the same failure: **an approval or a piece of real work that never became a tracked, reconciled artifact.**

---

## THE RULE (one line)

> **No approval without an artifact; no artifact without reconciliation.**

### Clause 1 — Every approval creates a tracked stub (within 24h)
When the Guardian/Board **approves** anything (a matter, a filing, a build, a memo, a decision), a **tracked stub must exist within 24 hours**: a matter file (`MATTER.md`), a bead, a KG node, or a task entry — carrying status `stub` until worked. An approval with no artifact after 24h is **drift** and is flagged (Clause 3).

### Clause 2 — Every production session reconciles its output before close
When a session produces **real output** (video, experiment, code, filing, deck), that output must be **reconciled into a status doc** (the relevant CONTEXT.md / status brief / KG node) **before session close** — not left as raw files on disk. Output living only on disk is a **capture failure** under [[session-close-harvest]].

### Clause 3 — Daily contradiction scan is mandatory to close, not just report
The **morning briefing** already runs a board-minutes-vs-filesystem contradiction scan (6 open on 2026-07-04). This rule makes each listed contradiction a **tracked item that must be closed or explicitly deferred with a reason** — reporting drift without an owner is no longer sufficient.

**Preventive counterpart (added 2026-07-29):** Clause 3 above is DETECTIVE — it catches the "approved
but no artifact" pattern after the fact, via the daily scan. The PREVENTIVE half now lives in
`_warehouse/processes/ceo-session-boot.md` (Rule A, "no bare 'approved' claims"): any "approved" /
"complete" / "done" / "✅" / "resolved" status must carry a concrete, verifiable artifact pointer in the
same edit that makes the claim, or be written honestly as "approved in principle, artifact pending."
The two are one system, not parallel ones — Rule A stops the gap from opening; Clause 3 catches whatever
gets through anyway.

---

## WHAT COUNTS AS "RECONCILED"

An item is reconciled when **all three** are true:
1. The **board/decision record** references it.
2. A **filesystem artifact** exists (matter, memo, code, status doc) matching that record.
3. The **status doc** (company CONTEXT.md or holding briefing) reflects the current real state.

If any one is missing → `status: drift`, with an owner and a due date.

---

## ENFORCEMENT

- **Owner:** CEO Genesis Holdings avatar (holding-level), each company CEO avatar (company-level).
- **Cadence:** checked at every session close (harvest), every morning briefing (contradiction scan), every board meeting (open-drift review as agenda item 1).
- **Applies to:** all avatars that record decisions or produce deliverables; all `paperclip-task-manager`, `conversation-harvester`, and briefing tooling.
- **Governance:** ratified at quarterly Warehouse review alongside `creative-quality-gate` and `reasoning-capture-protocol`.

---

## FIRST APPLICATION (close the current 6)

| # | Drift | Close action | Owner |
|---|-------|-------------|-------|
| 1 | LEX matters approved, not opened | Open LEXA-002/003/004 (LEX pack) | LEX/CEO |
| 2 | $SAP memo approved, absent | File $SAP classification memo (LEX pack) | LEX |
| 3 | AGORA/GENESIS.md still "TRUSTI" | Reconcile SOUK rebrand | CEO |
| 4 | Temenos WB-07 no live signal | Verify/record live trade in platform log | Temenos |
| 5 | Video/Conditional-Creativity only on disk | Reconciled into master plan v1.1 + this session ✅ | CEO |
| 6 | Harvest 44% coverage, stale beads | Run 159-signal synthesis; update graph | Harvester |

---

*decision-artifact-reconciliation.md | Genesis Holdings Warehouse | RATIFIED 2026-07-04 — MANDATORY*
*Instituted by Guardian directive 2026-07-04. The third leg of the capture triad: harvest (capture) + reasoning-capture (capture the why) + reconciliation (capture ≡ reality).*
