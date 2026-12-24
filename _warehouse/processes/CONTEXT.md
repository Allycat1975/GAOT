# PROCESSES — CONTEXT
## Genesis Holdings | Warehouse — Recurring Process Definitions
### Layer 3: Subfolder Context | JvC Compliant

---

## PURPOSE

This folder holds the recurring, ongoing process definitions that keep Genesis Holdings coherent —
the capture-and-reconcile stack described in `PROCESS_INDEX.md`. This folder already has its own
maintained index — **do not duplicate it here.**

**Load first:** `PROCESS_INDEX.md` — the one map of every operating process, in the order work
flows through them, plus the tooling table and known-gaps log.

---

## WHAT'S HERE (verified 2026-07-31) — recurring process files + the index

| File | One line (from `PROCESS_INDEX.md`) |
|---|---|
| `PROCESS_INDEX.md` | The index itself — load first |
| `graph-first-retrieval.md` | Query the graph before asserting any status/fact/open item |
| `session-close-harvest.md` | Capture what happened into the graph + a Bead per session |
| `reasoning-capture-protocol.md` | Capture the *why* behind decisions, not just the what |
| `decision-artifact-reconciliation.md` | No approval without an artifact; no artifact without reconciliation |
| `ceo-operational-awareness.md` | Every produced deliverable gets a per-CEO inventory row |
| `brand_identity_playbook.md` | Brand system standards |
| `usage-efficiency-protocol.md` | Do the same work for ~40% less limit usage — context/session/subagent discipline |
| `delegated-authority-matrix.md` | GREEN act / AMBER act+notify / RED Guardian-only, by reversibility |
| `customer-discovery-standard.md` | Discovery sized by how many people must say yes |
| `market-and-outreach-expansion-search.md` | MOES — the breadth engine for market/partner search |
| `cooperative-leverage-and-value-exchange.md` | The Civilisation Principle made commercial — value exchange before cash spend |
| `founder-capacity-genie-engagement.md` | GENIE-ID room engagement for founder-leverage outreach |
| `ceo-session-boot.md` | Session-open boot sequence for CEO avatars |
| `role-harness-certification-standard.md` | Minimum certifiable package for a deployable, automatable role harness |
| `project-cro-opportunity-to-rollout.md` | Full Project CRO activation from knowledge recovery to optimal rollout and atomic backlog |

(`creative-quality-gate` appears in the stack at position 5 but lives as a **skill**, not a file
here — `../skills/creative-quality-gate/`.)

---

## ROUTING TABLE

| Task | File | Notes |
|---|---|---|
| All operating processes + how they compose | `PROCESS_INDEX.md` | Per root CLAUDE.md routing table |
| Usage/cost efficiency — standing rules every session | `usage-efficiency-protocol.md` | Per root CLAUDE.md routing table |
| Session Close Harvest Protocol | `session-close-harvest.md` | Per root CLAUDE.md routing table |
| What can an avatar act on without Guardian sign-off | `delegated-authority-matrix.md` | GREEN/AMBER/RED by reversibility |
| Whether a role is ready for automation or still only a prompt package | `role-harness-certification-standard.md` | Separates readiness score from licence state |
| Before spending cash on a partner/deal | `cooperative-leverage-and-value-exchange.md` | Scan owned/cross-Project/partner contributions first |
| Sizing a discovery effort | `customer-discovery-standard.md` | 8 conversations → 20-30+design partners → institutional → counterparty recruitment |
| Searching a market/field for assets or contacts | `market-and-outreach-expansion-search.md` | MOES — web-verified, ranked by leverage |
| Starting or resetting a Project CRO | `project-cro-opportunity-to-rollout.md` | Verify the whole Project, close every opportunity route, design leverage and produce the executable rollout |

---

## KNOWN GAPS (from `PROCESS_INDEX.md`, current as of 2026-07-13)

The one **remaining true gap**: the graph node-conversion backlog — `harvest_convert.py` needs the
Anthropic key in GCE Secret Manager; roughly 14 queue files / ~2,600 signals are captured but not
yet distilled into graph nodes. Tracked as D6 in `boards/DRIFT_REGISTER.md` (outside this folder).

---
*CONTEXT.md | `_warehouse/processes/` | Written 2026-07-29, updated 2026-07-31 | Points to the maintained PROCESS_INDEX.md rather than duplicating it.*
