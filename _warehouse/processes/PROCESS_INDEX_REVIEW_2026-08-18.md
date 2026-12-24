# PROCESS INDEX REVIEW — 2026-08-18

**Scope:** This review checks every numbered process (0–17) in `PROCESS_INDEX.md` against the supplied directory listing of `_warehouse/processes` (27 files), and verifies descriptions against the one supplied process document (`drift-prevention-protocols.md`). Only the index and that one protocol file were supplied; all other process files were not available for content verification.

---

## VERIFIED: Entries whose named file exists in the listing

| # | Process | File present? |
|---|---------|---------------|
| 0 | graph-first-retrieval | ✅ `graph-first-retrieval.md` |
| 1 | session-close-harvest | ✅ `session-close-harvest.md` |
| 2 | reasoning-capture-protocol | ✅ `reasoning-capture-protocol.md` |
| 3 | decision-artifact-reconciliation | ✅ `decision-artifact-reconciliation.md` |
| 4 | ceo-operational-awareness | ✅ `ceo-operational-awareness.md` |
| 6 | brand_identity_playbook | ✅ `brand_identity_playbook.md` |
| 7 | usage-efficiency-protocol | ✅ `usage-efficiency-protocol.md` |
| 8 | delegated-authority-matrix | ✅ `delegated-authority-matrix.md` |
| 9 | customer-discovery-standard | ✅ `customer-discovery-standard.md` |
| 10 | market-and-outreach-expansion-search | ✅ `market-and-outreach-expansion-search.md` |
| 11 | cooperative-leverage-and-value-exchange | ✅ `cooperative-leverage-and-value-exchange.md` |
| 12 | founder-capacity-genie-engagement | ✅ `founder-capacity-genie-engagement.md` |
| 13 | drift-prevention-protocols | ✅ `drift-prevention-protocols.md` |
| 14 | role-harness-certification-standard | ✅ `role-harness-certification-standard.md` |
| 15 | project-cro-opportunity-to-rollout | ✅ `project-cro-opportunity-to-rollout.md` |
| 16 | subagent-briefing-and-pacing-standard | ✅ `subagent-briefing-and-pacing-standard.md` |
| 17 | creative-commission-orchestration | ✅ `creative-commission-orchestration.md` |

**All 17 numbered processes have a matching file in the listing.** No numbered entry is absent.

---

## SPECIAL CASES

### Process 5 — creative-quality-gate
The index lists it as a **skill**, not a process file:
> `_warehouse/skills/creative-quality-gate/` (skill)

The directory listing contains no `creative-quality-gate` file under `_warehouse/processes`. This is **consistent with the index's own claim** — the index explicitly places it outside the processes directory. However, the listing supplied does not include `_warehouse/skills/`, so the existence of the skill directory itself **could not be verified** from the supplied material.

---

## CONTENT VERIFICATION — Process 13 (the only process document supplied)

The index's description of Process 13 is **substantively supported** by `drift-prevention-protocols.md`:

- The index says: "**PREVENTIVE, not detective.** Two real-time `PostToolUse` hooks (KG-write gate, routing-table gate)… plus two instruction-level rules (evidence-linked approvals, dedupe-before-write)." The protocol file confirms: "Protocol 1 — Real-time knowledge-graph write gate (hook, PREVENTIVE)" and "Protocol 2 — Real-time routing-table integrity gate (hook, PREVENTIVE + detective backstop)", plus "Protocol 3 — Evidence-linked status claims (instruction discipline, PREVENTIVE, judgement-based)" and "Protocol 4 — Dedupe-before-write discipline (instruction discipline, PREVENTIVE, judgement-based)".
- The index's claim that the stack 0–12 is "detective" is echoed: "Everything in `PROCESS_INDEX.md`'s capture stack before today was **detective**: it noticed drift after the fact."
- The index's tooling table lists `check_index_sync.ps1` + `hook_post_write_check.ps1` for Protocol 1 and `check_routing_integrity.ps1` + `hook_post_routing_edit_check.ps1` for Protocol 2. The protocol file confirms both file pairs and their wiring: "wired in `.claude/settings.json`" (Protocol 1) and "wired in `.claude/settings.json` as a second `PostToolUse` entry alongside Protocol 1" (Protocol 2).
- The index's claim that the hooks "fire on every relevant `Write\|Edit`" is supported: Protocol 1 is "a `PostToolUse` hook on `Write|Edit`, scoped inside the script to files under `_warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons}/`"; Protocol 2 is "scoped to `Write|Edit` on any file literally named `CLAUDE.md`, `GENESIS.md`, or `CONTEXT.md` anywhere in the tree."
- The index's claim that Protocol 3 is cross-referenced from `decision-artifact-reconciliation.md` (Clause 3) is supported: "Cross-referenced from `_warehouse/processes/decision-artifact-reconciliation.md` (Clause 3) as its preventive counterpart — Clause 3 remains the detective backstop."
- The index's claim that Protocol 4 is reinforced in `_warehouse/skills/conversation-harvester/SKILL.md` (v1.2) is supported: "Rule B in `ceo-session-boot.md` + reinforced in `_warehouse/skills/conversation-harvester/SKILL.md` (v1.2)."

**One discrepancy noted:** The index's KNOWN GAPS section says "all three closed 2026-07-13" but then lists seven items (1–7), including items dated 2026-07-29, 2026-07-31, and 2026-08-02. The header "all three closed 2026-07-13" is internally inconsistent with the seven items listed, several of which post-date that. This is a factual inconsistency in the index itself, not a file-presence issue.

---

## WHAT COULD NOT BE VERIFIED

- **Content of processes 0–12 and 14–17:** Only `drift-prevention-protocols.md` was supplied. The index's one-line descriptions for these processes could not be checked against their files.
- **Process 5's skill directory** (`_warehouse/skills/creative-quality-gate/`): not in the supplied listing scope.
- **Tooling files** referenced in the index's TOOLING table (e.g., `batch-harvest.ps1`, `harvest_convert.py`, `approve_nodes.py`, `aggregate_beads.py`, `role_harness_audit.py`, the `morning_briefing/` and `stage05/` directories, `.claude/agents/`, `deploy_avatars.ps1`): none of these paths appear in the supplied directory listing, which covers only `_warehouse/processes`. Their existence is **unverified**.
- **The "Remaining true gap"** (graph node-conversion backlog, ~14 queue files / ~2,600 signals, tracked as D6): no drift register was supplied, so this claim could not be independently confirmed.

---

## SUMMARY

Every numbered process (0–17) in `PROCESS_INDEX.md` has a corresponding file present in the `_warehouse/processes` listing. Process 5 is correctly identified by the index as a skill outside the processes directory, though its existence could not be confirmed from the supplied scope. The one process document supplied (`drift-prevention-protocols.md`) substantively supports the index's description of Process 13, including its four protocols, file references, and wiring. The index's KNOWN GAPS header ("all three closed 2026-07-13") is internally inconsistent with the seven items listed, several dated later. All other process contents, tooling files, and the drift register remain unverified from the supplied material.