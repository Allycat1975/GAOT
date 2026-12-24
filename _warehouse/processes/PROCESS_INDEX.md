# GENESIS — PROCESS INDEX
## The one map of every operating process and how they compose
### Created 2026-07-13 (system-coherence pass). Load this before invoking or writing a process.

The processes below are NOT independent — they are one **capture-and-reconcile stack** with a single
purpose: **nothing produced, decided, or reasoned is ever lost, drifts from reality, or sits unowned.**
If you are adding a process, place it in this stack; don't create a parallel silo.

---

## THE STACK (in the order work flows through it)

| # | Process | One line | Lives at | Cadence |
|---|---------|----------|----------|---------|
| **0** | **graph-first-retrieval** ⭐ | **READ before you assert.** Query the graph before stating any status/fact/open item. A resolved node outranks any planning doc. | `_warehouse/processes/graph-first-retrieval.md` | **EVERY assertion, every avatar** |
| 1 | **session-close-harvest** | Capture WHAT happened (decisions/insights/built) into the graph + a Bead per session | `_warehouse/processes/session-close-harvest.md` | any checkpoint + session close |
| 2 | **reasoning-capture-protocol** | Capture the WHY behind decisions (not just the what) | `_warehouse/processes/reasoning-capture-protocol.md` (consolidated here 2026-07-13) | with each decision |
| 3 | **decision-artifact-reconciliation** | No approval without an artifact; no artifact without reconciliation. Kills board-vs-filesystem drift | `_warehouse/processes/decision-artifact-reconciliation.md` | session close + briefing + board mtg |
| 4 | **ceo-operational-awareness** | Every produced deliverable → a per-CEO inventory row (PRODUCED→ACTIONED→SHIPPED), surfaced daily | `_warehouse/processes/ceo-operational-awareness.md` | on production + daily briefing + CEO session-open |
| 5 | **creative-quality-gate** | QC gate for creative/AI-generated output before it ships | `_warehouse/skills/creative-quality-gate/` (skill) | before any creative ship |
| 6 | **brand_identity_playbook** | Brand system standards | `_warehouse/processes/brand_identity_playbook.md` | brand work |
| 7 | **usage-efficiency-protocol** | Do the same work for ~40% less limit usage — context/session/subagent discipline | `_warehouse/processes/usage-efficiency-protocol.md` | EVERY session (open + close) |
| **8** | **delegated-authority-matrix** ⭐ | **The execute side.** GREEN act / AMBER act+notify / 🔴 RED Guardian-only, split by *reversibility*. Turns the board from advisory to operating. | `_warehouse/processes/delegated-authority-matrix.md` | every action, every avatar |
| **9** | **customer-discovery-standard** | Discovery sized by *how many people must say yes*: 8 conversations → 20-30 + design partners → institutional programme → counterparty recruitment | `_warehouse/processes/customer-discovery-standard.md` | before further build spend on any commercial line |
| **10** | **market-and-outreach-expansion-search (MOES)** ⭐ | **The breadth engine.** Take the goal, search the WHOLE field — every platform/enterprise/JV/market for an asset — at ARIA depth (web-verified), rank by leverage, surface NEW earners, flag paper-triggers. Ends "we named 2 contacts." | `_warehouse/processes/market-and-outreach-expansion-search.md` | per asset "from the beginning"; re-run on market shift / new asset |
| **11** | **cooperative-leverage-and-value-exchange** | **The Civilisation Principle made commercial.** Before cash spend, scan every owned, cross-Project, and partner contribution; design bilateral/triangular/portfolio exchanges; measure cash avoided, profit efficiency, rights retained, and the cooperative multiplier. | `_warehouse/processes/cooperative-leverage-and-value-exchange.md` | every Project CRO, material deal, capacity request, and cash approval |
| **12** | **founder-capacity-genie-engagement** | **The founder-leverage layer.** Preload a target-specific GENIE-ID room to present, discover, configure value exchange and qualify autonomously; send the founder only a decision-ready handoff. | `_warehouse/processes/founder-capacity-genie-engagement.md` | every target campaign, discovery programme, and founder contact request |
| **13** | **drift-prevention-protocols** ⭐ | **PREVENTIVE, not detective.** Two real-time `PostToolUse` hooks (KG-write gate, routing-table gate) that catch mechanical drift the instant it's written, plus two instruction-level rules (evidence-linked approvals, dedupe-before-write) for drift that needs judgement, not just a file check. Built because everything else in this stack (0-12) only notices drift after the fact. | `_warehouse/processes/drift-prevention-protocols.md` | Protocols 1-2 fire on every relevant `Write\|Edit`; 3-4 apply to every avatar session |
| **14** | **role-harness-certification-standard** ⭐ | **The certifiability gate for roles.** Defines the minimum package for a deployable role harness: authority envelope, KB, skills, process/workflow/tool links, evidence contract, renewal triggers, and the split between readiness score and licence state. This is the layer that stops a rich prompt from masquerading as an automatable operating role. | `_warehouse/processes/role-harness-certification-standard.md` | every new role, role promotion, automation candidate, and role upgrade |
| **15** | **project-cro-opportunity-to-rollout** ⭐ | **The complete commercial activation engine.** Initiate a real Project CRO, discover and verify the whole Project/Group knowledge surface, close the market/target/opportunity universe, apply Cooperative Leverage, challenge inherited strategy, and produce the optimal rollout plus atomic execution backlog. | `_warehouse/processes/project-cro-opportunity-to-rollout.md` | every new/renewed Project CRO, full commercial snapshot, strategy reset, or material opportunity change |
| **16** | **subagent-briefing-and-pacing-standard** | **Five reusable dispatch lessons.** State ownership explicitly when briefing agents on internal-subsidiary work (avoids false IP-laundering refusals); pace parallel research sweeps against session rate limits; ship a rendered visual preview alongside any commercial/design proposal, not markdown alone; pull real market-rate evidence before pricing a new offer; verify paid third-party vendor dependencies with a real call before promising delivery on them. | `_warehouse/processes/subagent-briefing-and-pacing-standard.md` | every subagent dispatch; every new commercial offer |
| **17** | **creative-commission-orchestration** | **The creative studio routing layer.** Classify a CEO creative request, appoint the correct Creative Director, form a real specialist team, require artefact-based critique loops, and give the Graphic Designer an explicit identity-development mandate before downstream production. | `_warehouse/processes/creative-commission-orchestration.md` | every brand, identity, campaign, product UX, web or motion commission |
| **18** | **discovery-room-construction-protocol** ⭐ | **How one room is built for one named person.** Intent first — write what this person will *do* afterwards, or there is no room. Then the person file, the per-person access map, a **mandatory operable object** (they run the mechanism, not read about it), a mandatory disagreement module, intent-tied qualification, and the eight activation gates. Extends the Process 12 room concept from "target-specific" to "person-specific". | `_warehouse/processes/discovery-room-construction-protocol.md` | every GENIE-ID discovery room, any intent (endorse / evaluate / commit / exchange / decide / teach), any Group |

---

## HOW THEY COMPOSE (the data flow)

```
work / decision in chat
  → (1) session-close-harvest  →  conversation_graph nodes + _beads/*_SESSION_*
  → (2) reasoning-capture      →  the WHY recorded alongside the decision
  → (4) ceo-operational-awareness → _inventory/<ceo> row (PRODUCED)
  → (3) decision-artifact-reconciliation → verifies node ≡ artifact ≡ status doc (else status: drift)
  → (11) cooperative leverage scan → contribution/capacity ledger + rights schedule + multiplier
  → (12) GENIE-ID engagement → autonomous presentation/discovery + qualified founder handoff
  → aggregate_beads.py → _beads/AGGREGATE_LATEST.md
  → MORNING BRIEFING (daily) surfaces: capture health, per-CEO inventory (§A3), open drift
  → STAGE 05 (monthly) reads all of it → improvement proposals → Guardian
role / avatar build or upgrade
  → (14) role-harness-certification-standard → certified harness package + readiness/licence decision
  → `.claude/agents/` deployment or automation surface only after the gate passes
Project CRO activation or strategy reset
  → (15) project-cro-opportunity-to-rollout → verified snapshot + complete opportunity universe
  → (11) Cooperative Leverage + (12) GENIE founder-capacity execution
  → optimal rollout + atomic backlog + reconciled Group/Project ledgers
```

**Enforcement owner:** `ceo_genesis_holdings` avatar (holding) + each company CEO avatar.
**The three anti-drift rules together = the capture triad:** capture (1) + capture-the-why (2) +
capture≡reality (3), with (4) adding ownership so captured work is also *actioned*.

**(7) usage-efficiency-protocol is the discipline layer OVER the whole stack** — the capture triad
ensures nothing is lost; (7) ensures capture and work are done *cheaply* (context, session length,
subagent spend). Enforced at the same two moments as capture: session open (pre-flight) and session
close (hygiene line in the harvest checkpoint).

---

## TOOLING EACH PROCESS RELIES ON

| Tool | Serves |
|---|---|
| `_warehouse/tools/conversation_graph/batch-harvest.ps1` | (1) capture — signals + one Bead/session + auto deliverable candidates → `_inventory/_queue/` (4.1, routed by path) |
| `_warehouse/tools/conversation_graph/harvest_convert.py` | (1) signals → graph nodes |
| `_warehouse/tools/conversation_graph/harvest_review_server.py` + `kg_accept_nodes.py` | (1) J.7 review-gated approval and Beads-backed acceptance |
| `_warehouse/tools/aggregate_beads.py` | roll-up for the briefing |
| `_warehouse/tools/morning_briefing/` | surfaces (3)(4) daily |
| `_warehouse/tools/stage05/` | the monthly self-improvement pass |
| `.claude/agents/` (from `_warehouse/avatars/` via `deploy_avatars.ps1`) | the CEOs/roles that own the processes |
| `_warehouse/tools/conversation_graph/check_index_sync.ps1` + `hook_post_write_check.ps1` | (13) Protocol 1 — real-time KG index/disk sync gate, wired in `.claude/settings.json` |
| `_warehouse/tools/routing_integrity/check_routing_integrity.ps1` + `hook_post_routing_edit_check.ps1` | (13) Protocol 2 — real-time routing-table integrity gate, wired in `.claude/settings.json` |
| `_warehouse/tools/role_harness_audit.py` | (14) warehouse-wide role/ avatar certifiability scan — readiness score + licence state |

---

## KNOWN GAPS — all three closed 2026-07-13 (coherence pass)

1. ✅ **reasoning-capture-protocol consolidated into `processes/`** — all six processes now live together;
   old `knowledge/techniques/` path is a pointer stub.
2. ✅ **session-close-harvest → inventory wired** (manual, 4.2) AND **automatic deliverable capture built**
   (4.1): `batch-harvest.ps1` now detects Write/Edit events and writes provisional deliverable candidates to
   `_inventory/_queue/DELIVERABLES_<ts>.md`, routed to the owning CEO by artifact path. CEO confirms into the ledger.
3. ✅ **Drift is now tracked, not just reported** — `boards/DRIFT_REGISTER.md` is the tracked list (owner+due on
   every row); the morning briefing maintains it (Clause 3: add/update/close). Stale company CONTEXT.md >14d and
   every board-vs-filesystem contradiction land here until reconciled.
4. ✅ **Prevention, not just detection, closed 2026-07-29** — the whole stack above (0-12) is detective:
   it notices drift after the fact. Process **13, `drift-prevention-protocols`**, adds the preventive half:
   2 real-time `PostToolUse` hooks (KG-write gate, routing-table gate) that catch mechanical drift the
   instant it's written, plus 2 instruction-level rules (evidence-linked approvals, dedupe-before-write) for
   drift that needs judgement a hook can't automate. See `drift-prevention-protocols.md` for the full map
   and why each pattern got the treatment it did.
5. ✅ **Role-harness certifiability layer added 2026-07-31** — process **14,
   `role-harness-certification-standard`**, plus real workflows and `_warehouse/tools/role_harness_audit.py`,
   closes the previously-identified gap between "role prose exists" and "role is safe to automate". Readiness
   score is now explicitly separated from licence state, following the same logic as the University work.
6. ✅ **Project CRO activation layer added 2026-07-31** — process **15,
   `project-cro-opportunity-to-rollout`**, its runnable workflow and dedicated skill bind the existing
   retrieval, market-expansion, discovery, Cooperative Leverage and GENIE processes into one closure-tested
   sequence. This prevents document classification or inherited-strategy summaries from masquerading as a
   complete commercial snapshot.

7. ✅ **Subagent-dispatch and pacing lessons captured 2026-08-02** — process **16,
   `subagent-briefing-and-pacing-standard`**, written during the DBread build after five concrete,
   costly incidents in one session (a false-positive IP-laundering refusal from an under-briefed
   agent, a session rate-limit exhaustion from firing too many parallel sweeps, a Guardian
   preference for rendered previews over markdown reports, cheap market-rate evidence that
   improved pricing confidence, and a paid vendor — fal.ai — found to be out of balance only
   because a real API call was made rather than assumed). None of these are DBread-specific;
   logged at the Warehouse level so any future subagent dispatch benefits.

**Remaining true gap (needs the VM, not a coherence fix):** the graph node-conversion backlog —
`harvest_convert.py` needs the Anthropic key in the GCE Secret Manager; ~14 queue files / ~2,600 signals are
captured (state + Beads current) but not yet distilled into graph nodes. Tracked as D6 in the drift register.

---
*PROCESS_INDEX.md | Genesis Holdings Warehouse | 2026-07-13, updated 2026-08-02 (Process 16 - subagent-briefing-and-pacing-standard) | Maintained alongside any process add/change.*
