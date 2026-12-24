---
name: ceo-operational-awareness
type: process
version: 1.0
status: APPROVED — Guardian sign-off 2026-07-13 (Critical Rule 3 / J.7)
created: 2026-07-13
approved: 2026-07-13
author: ceo_genesis_holdings (avatar)
guardian_approval: GRANTED 2026-07-13
guardian_dispositions:
  - "8.1 Process + batch-harvest deliverable-detection enhancement: APPROVED"
  - "8.2 Ledger location: holding-side `_inventory/` only, Phase 1 (recommendation accepted)"
  - "8.3 Company→CEO map: ACCEPTED. FOREST/IPA→ceo_platform_web3, Temenos→ceo_temenos, SOUK/TRUSTI/AGORA→ceo_agora_protocol, Holding→ceo_genesis_holdings. OPEN: LEX has no dedicated CEO avatar — deploy one or assign, Guardian to confirm."
applies_to: ALL Genesis CEOs — ceo_genesis_holdings (holding), ceo_platform_web3 (FOREST), ceo_temenos, AGORA/SOUK CEO, LEX CEO, and every company/group CEO
builds_on:
  - _warehouse/processes/session-close-harvest.md (v1.1)
  - _warehouse/tools/conversation_graph/batch-harvest.ps1 (chat->Beads bridge, R4)
  - _warehouse/knowledge/conversation_graph/ (Conversation Knowledge Graph)
  - boards/MORNING_BRIEFING_LATEST.md (daily 7am scheduled task)
  - _warehouse/knowledge/conversation_graph/insights/ownership-gap-not-blocker-pattern.md
  - _warehouse/knowledge/conversation_graph/insights/approved-decisions-lack-evidence-trail.md
---

# CEO OPERATIONAL AWARENESS
## Making "produced" impossible to miss — one live ledger per CEO

> **PROPOSAL — AWAITING GUARDIAN APPROVAL.** This is a proposed Warehouse process.
> Per Critical Rule 3 no component is authoritative without explicit Guardian sign-off.
> It also proposes an enhancement to a Warehouse tool (`batch-harvest.ps1`), which is
> itself a Warehouse change requiring Guardian approval. Nothing here is live until the
> Guardian approves the decisions in Section 8.

---

## 0. THE PROBLEM THIS FIXES (Guardian's own words)

> "We build products for people and then 'miss' them."

The worked example: a full FOREST outreach corpus — 21-contact BD track, InventRight/SAIPA
calibration recruitment, ARIA consulting offer, R2 attestation pitch, press pitches, the
Microsoft IATP open letter, social assets, a workshop abstract, and a hosted TRUSTI calculator
— was produced weeks ago (files live at `genesis_holdings/outreach/`) and then forgotten. Never
surfaced to the owning CEO, never actioned. It took a direct file-verified audit
(`outreach/REENGAGEMENT_PLAN_2026-07-13.md`) to rediscover it — and that audit found the corpus
had *rotted in place* (unfilled `[arXiv link]` placeholders, unhosted calculator, no send).

The requirement: **The CEOs KNOW what is happening in their operations.** Produced deliverables
must never again be built-and-missed. Delegation is being formalised as
**Guardian -> CEO (per company/group) -> role routing** for everything.

---

## 1. ROOT CAUSE — why work "produced on the side" escapes CEO awareness

The break is precise and it is in the **harvest -> graph -> CEO** chain. It is not one bug;
it is a structural mismatch between what the graph captures and what a CEO needs to see.

**1.1 The harvester captures *signals about* work, not the *artifacts* of work.**
`batch-harvest.ps1` scans session JSONL for keyword signals (DECISION / CONTEXT / INSIGHT /
LESSON — see its `$decisionKw`/`$contextKw` lists) and distils them into knowledge atoms. A file
being *written* is not a keyword signal. A 12-asset corpus can be produced without any chat line
matching "APPROVED / LIVE / COMPLETE / DEPLOYED", so the production event generates **no node at
all** — or, worse (see 1.4), a node about a *claim* rather than the artifact.

**1.2 The graph has no node type for a produced deliverable, and no action lifecycle.**
Node types are DECISION / CONTEXT / INSIGHT / METHOD / LESSON. None represents "a thing we built
for a company that now needs to be actioned." The `status:` field (`resolved | open | superseded`)
describes *knowledge validity*, not *deliverable action-state* (produced / actioned / shipped /
missed). There is nowhere for "built but not sent" to be a first-class, trackable fact.

**1.3 The graph is PULL, not PUSH, and it is not owned by a CEO.**
Nodes carry a `relevance:` list of avatar slugs, but that only means "load this when relevant."
Nothing routes a produced deliverable *into an owning CEO's field of view*. The graph is a
passive library read on demand; a missed deliverable sits there silently because no one is
required to look, and no one owns the looking.

**1.4 What did land was a *false status*, unverified against evidence.**
The one thing the graph did capture about the FOREST corpus was the node
`context/p00-pa-endorsement-outreach-live.md` asserting "7/7 academic emails SENT 2026-07-10" —
harvested from a chat assertion, never checked against the filesystem. The reengagement audit
puts this at ~85% **not** actually sent (placeholders intact, no Gmail in-env, no reply/follow-up
tracking). This is exactly the standing insight `approved-decisions-lack-evidence-trail.md`:
*a status label in a doc does not mean the action happened.* The graph amplified a claim instead
of tracking a deliverable.

**1.5 Beads are per-session, not per-deliverable, and aggregate manually.**
The chat->Beads bridge writes **one Bead per harvested session** (`batch-harvest.ps1` lines
~180-218), tagged by signal counts. A session that produces ten deliverables produces one Bead
that says "N signals captured" — the individual deliverables are invisible, and upward
aggregation is still manual.

**Net:** a produced corpus falls through every gap — too granular for a session-Bead, not a
"decision/insight," never pushed to an owner, and if mentioned at all it is captured as an
unverified claim. **Built-and-missed is the default outcome, not an accident.**

---

## 2. THE FIX IN ONE SENTENCE

Give every CEO a **live Operational Inventory** — a per-CEO ledger of every deliverable produced
for their company, each with an owner and an action-status lifecycle — **fed automatically from
the existing harvest/Beads flow**, **surfaced on a fixed cadence** (morning briefing + CEO
session-open), and **closed only against filesystem/dispatch evidence**.

Four moving parts, each bolted onto something that already exists:

| Part | Bolts onto | New artifact |
|---|---|---|
| INVENTORY (the ledger) | Conversation Graph philosophy (grep-able markdown) | `_inventory/<ceo>_INVENTORY.md` |
| CAPTURE (register a deliverable) | `batch-harvest.ps1` + session-close checkpoint | `_inventory/_queue/` + one inventory row |
| SURFACE (review cadence) | `MORNING_BRIEFING_LATEST.md` + CEO session-open ritual | briefing section + avatar rhythm |
| DELEGATE (route to closure) | chat->Beads bridge + Warehouse roles | one Bead per deliverable |

---

## 3. THE OPERATIONAL INVENTORY (the ledger)

**3.1 Where it lives.**
One ledger per CEO, at holding level:

```
genesis_holdings/_inventory/
  INVENTORY_INDEX.md                     <- holding roll-up (all CEOs, all MISSED/BLOCKED)
  ceo_platform_web3_INVENTORY.md         <- FOREST + IP ACCESS platform deliverables
  ceo_temenos_INVENTORY.md               <- Temenos / DEGENS / Prometheus deliverables
  ceo_agora_souk_INVENTORY.md            <- SOUK / TRUSTI deliverables
  ceo_lex_INVENTORY.md                   <- LEX deliverables
  ceo_genesis_holdings_INVENTORY.md      <- holding-level deliverables
  _queue/                                <- capture queue (see Section 4)
```

Holding level is chosen deliberately: it respects **Critical Rule 1** (do not modify
brand/standalone workspace files — the ledgers are new holding-level files, not edits to
AGORA/LEX/IP ACCESS), and it keeps the Guardian's single pane of glass in one place, consistent
with how the FOREST reengagement plan already lives under `genesis_holdings/outreach/`.
*(Alternative — one ledger inside each company workspace — is a Guardian decision, Section 8.2.)*

**3.2 Format.** Grep-able markdown table (same design bet as the Conversation Graph: tags/columns
drive search in Phase 1, tooling later). One row per deliverable:

```
| ID | Title | Artifact path(s) | Produced | Owner CEO | Delegate role | Status | Last verified | Evidence | Next action + due |
```

- **ID** — `<CEO-prefix>-D001` (e.g. `FOREST-D001`), stable, never reused.
- **Artifact path(s)** — absolute or workspace-relative path(s) to the produced file(s). This is
  the anti-"missed" anchor: the deliverable IS a file, and the row points at it.
- **Status** — the lifecycle in 3.3.
- **Last verified** — the date a human/agent last checked the artifact against its claimed status.
  A status with no recent verification is treated as unverified (addresses insight 1.4).
- **Evidence** — for SHIPPED, the proof (dispatch record, live URL, on-chain tx, trade log). **No
  row reaches SHIPPED without evidence** (Critical enforcement of `approved-decisions-lack-evidence-trail`).

**3.3 Status lifecycle.**

```
PRODUCED  -> ACTIONED -> SHIPPED
   |            |
   |            +--> BLOCKED (genuine, named blocker — not "unowned")
   +--> MISSED (produced, aged past threshold, still no owner/next-step)
```

- **PRODUCED** — artifact exists, not yet actioned by the CEO. Default on capture.
- **ACTIONED** — CEO has assigned a delegate role + a next action + a due date.
- **SHIPPED** — done and **evidence-verified**. Terminal (success).
- **BLOCKED** — has a real, named blocker. Must name the blocker and what resolves it.
- **MISSED** — produced and aged out (see 5.3) with no owner and no next step. This is the state
  this whole process exists to prevent. Per `ownership-gap-not-blocker-pattern`, a MISSED item is
  **unowned, not blocked** — the fix is a named owner + deadline, *not* re-flagging it as priority.

**3.4 Who updates it.**
- CAPTURE (Section 4) appends new PRODUCED rows — semi-automated.
- The **owning CEO** owns every status transition after PRODUCED. This is the accountability line:
  the CEO cannot claim not to know — the ledger is theirs.
- SURFACE (Section 5) never edits status; it only reads and reports.

---

## 4. CAPTURE — how a produced deliverable reaches the right CEO's inventory

Two paths, both tied to the existing flow. Low friction is the whole point — capture that only
happens when someone remembers is capture that does not happen (the lesson of
`session-close-harvest.md` itself).

**4.1 Automatic path (LIVE — Guardian approved 2026-08-15).**
The harvester reads **tool-use events** (`Write` / `Edit`) as the actual file-production record.
In the same pass it detects created/modified files **outside** `_warehouse/` and outside
pure-config paths, and emits a **DELIVERABLE candidate** to `_inventory/_queue/DELIVERABLES_<ts>.md`:
artifact path, session id, date, and a *provisional* owner CEO derived from a workspace->CEO map
(4.3). It then runs `_warehouse/tools/inventory/sync_inventory_queue.ps1`, which idempotently
registers the batch as PRODUCED in every owning CEO ledger. **A file written IS the deliverable
signal** — no keyword required. Item-level triage and every later transition remain CEO-owned.

**4.2 Minimal-friction manual path (works today, no tooling change).**
`session-close-harvest.md`'s KNOWLEDGE CHECKPOINT template already has a
**"WHAT WAS BUILT / PRODUCED"** section. New rule: **every item listed there must be written as an
inventory row** (status PRODUCED) to the owning CEO's ledger — not merely noted in the checkpoint
output. This closes the exact gap that let FOREST slip: today production is *noted* and then
evaporates; henceforth production *lands in an owned ledger*.

**4.3 Ownership routing — by WHO IT IS FOR, not where it was typed.**
The FOREST corpus was produced in a `genesis_holdings` chat but is FOR FOREST
(`ceo_platform_web3`). Capture must route to the *owning company's* CEO. Rule:
- Default owner = the workspace's CEO (workspace->CEO map below).
- Override with an explicit `owner: <ceo-slug>` tag when the deliverable is for another company.
  One line, minimal friction.

Proposed workspace/company -> CEO map (**Guardian to confirm, decision 8.3**):

| Deliverable is for... | Owner CEO |
|---|---|
| FOREST / IP ACCESS platform + 8 brands | `ceo_platform_web3` |
| Temenos / DEGENS / Prometheus | `ceo_temenos` |
| SOUK / TRUSTI / AGORA | AGORA-SOUK CEO (avatar to confirm) |
| LEX | LEX CEO (avatar to confirm) |
| Holding-level (boards, grants, cross-company) | `ceo_genesis_holdings` |

**4.4 One Bead per deliverable (not just per session).**
When a deliverable is confirmed into a ledger, write a Bead via the existing bridge convention
(`_beads/<date>_DELIVERABLE_<ceo>_<id>.md`, level = company/group, tags `[deliverable, produced,
<ceo>]`). This makes each deliverable — not just each session — an auditable Bead, and gives the
upward aggregation something real to roll up.

---

## 5. SURFACE — how each CEO reviews their inventory so nothing sits silently

Two cadences: a passive daily push to the Guardian, and an active per-CEO ritual.

**5.1 Folded into the morning briefing (daily 7am, passive push).**
Extend the existing briefing (`boards/MORNING_BRIEFING_LATEST.md`, generated by the scheduled
task) with a **per-CEO Operational Inventory** block. For each CEO it lists:
- count of PRODUCED items older than the age threshold (MISSED-RISK),
- every MISSED item (red),
- every BLOCKED item with its named blocker.
The briefing already audits `CONTEXT.md` staleness — this extends the same daily audit from
"stale files" to "un-actioned deliverables." The Guardian sees drift the morning it starts.

**5.2 CEO session-open ritual (active pull).**
Add to each CEO avatar's Daily Operating Rhythm: **on any session for that company, read
`_inventory/<ceo>_INVENTORY.md` FIRST**, and open with:
> "Operational inventory: N produced, M un-actioned. Oldest un-actioned: <title>, produced D days
> ago. Recommended next action: <x>."
This mirrors the `ceo_genesis_holdings` existing "TYPICAL OPENING MOVES." A CEO can no longer
truthfully say "I didn't know it was built."

**5.3 Aging thresholds (proposed — Guardian may tune, 8.4).**
- PRODUCED > **7 days** with no delegate role assigned -> **MISSED-RISK** (amber; surfaced).
- PRODUCED/MISSED-RISK > **14 days** -> **MISSED** (red; named in briefing until owned).
The point is not the exact number; it is that *age triggers escalation automatically* so nothing
depends on someone remembering.

---

## 6. DELEGATE — CEO routes an un-actioned deliverable to closure

This is the formal **Guardian -> CEO -> role** loop, executed by the CEO on each un-actioned row:

1. **Assign.** CEO picks a delegate role from the Warehouse (`_warehouse/roles/`) and sets a
   concrete next action + due date. Status PRODUCED -> **ACTIONED**. Row fields "Delegate role"
   and "Next action + due" filled. (Per `ownership-gap-not-blocker-pattern`: a named owner + a
   date — re-flagging as "priority" is explicitly *not* delegation.)
2. **Track.** The deliverable's Bead (4.4) gets a delegation entry (tags `[delegated]`, delegate
   role, due date). This is the audit trail of the routing decision.
3. **Distinguish blocked from unowned.** If the delegate reports a genuine blocker, status ->
   **BLOCKED** with the blocker named and the resolver identified. If there is no blocker, it
   stays ACTIONED with an owner — it does *not* get to sit unowned again.
4. **Close against evidence.** On completion the delegate supplies evidence (dispatch record,
   live URL, tx hash, trade log). CEO verifies the artifact matches the claim, sets **Last
   verified** = today and status -> **SHIPPED** with the evidence path. **No SHIPPED without
   evidence** — this is the direct fix for the false "7/7 SENT" pattern (insight 1.4).
5. **Escalate to Guardian only where required.** Anything on the CEO avatar's "must surface"
   list (external send authorisation, contracts, IP, media) is surfaced to the Guardian in the
   standard escalation format — **surfaced, not resolved** (Critical Rule 4). Example live now:
   the FOREST corpus cannot SHIP without Guardian send-authorisation (Gmail not authorised
   in-env) — that is a Guardian action, correctly surfaced in the reengagement plan, not resolved
   by the CEO.

---

## 7. ADOPTION PLAN

**7.1 Pilot: FOREST (`ceo_platform_web3`) — the worked example of the miss.**
The FOREST outreach corpus is the reason this process exists, and it is *already fully
enumerated* — the asset-by-asset table in `outreach/REENGAGEMENT_PLAN_2026-07-13.md` is perfect
seed data. On approval, seed `_inventory/ceo_platform_web3_INVENTORY.md` with one row per asset
(all currently status PRODUCED / not-shipped): the 7 academic emails, 21-contact BD list,
InventRight+SAIPA, ARIA consulting offer, R2 attestation pitch, X thread, LinkedIn update, Hanson
blog comment, press pitches, Microsoft IATP open letter, workshop abstract, `trusti_calculator.html`.
Success test: within one week, every row is ACTIONED (owner + due) or SHIPPED (evidence) or
BLOCKED (named blocker + Guardian item) — **zero rows silently PRODUCED**.

**7.2 Next adopter: Temenos (`ceo_temenos`).**
Same pathology, high value: the "live trading" claim is a produced-and-unverified deliverable
(the 07-12 briefing flags "live" asserted with zero file corroboration — WB-07 gate, no trade
log). Temenos is the ideal second case because it exercises the *evidence-before-SHIPPED* rule on
a claim that is currently overstated.

**7.3 Then:** AGORA/SOUK, then LEX, then the IP ACCESS brand companies (which also have the
open "brands need company nodes" item). Roll one CEO at a time; each adoption is a Bead.

---

## 8. GUARDIAN DECISIONS — RESOLVED 2026-08-15

**8.1 — APPROVED: process + harvester enhancement (Warehouse changes, J.7).**
This process AND the proposed `batch-harvest.ps1` deliverable-detection enhancement (4.1) are
Warehouse changes. Both need Guardian sign-off before anything is wired.
Implemented in `batch-harvest.ps1` + `sync_inventory_queue.ps1`; idempotent reconciliation run
against all queue files on 2026-08-15.

**8.2 — CONFIRMED: holding-level ledgers only.**
Recommend holding-level `_inventory/` (respects Critical Rule 1; single Guardian pane). Decide
whether inventory files may ever be written *into* external workspaces (AGORA/LEX/IP ACCESS) or
must stay holding-side only. Recommendation: holding-side only, Phase 1.

**8.3 — CONFIRMED: company -> CEO ownership map (4.3).**
Routing depends on it, and some companies may not yet have a deployed CEO avatar (AGORA/SOUK, LEX
named as "to confirm"). Recommendation: confirm the map; where no CEO avatar exists, deploy one
from the Warehouse before that company adopts.

**Two pre-existing items to note (already surfaced elsewhere — do not re-litigate):**
- The false "7/7 SENT" status in the Warehouse node
  `context/p00-pa-endorsement-outreach-live.md` and in `CLAUDE.md` STATUS needs correction via
  the standard Warehouse update path — already flagged in `REENGAGEMENT_PLAN_2026-07-13.md` §4.6.
  This process does not modify those files; it prevents the *next* one.
- The 7 academic endorsement emails were sent by the Guardian personally on 2026-07-10 per the
  task brief; the reengagement plan's contrary read is noted but the Guardian's confirmation
  stands and is not re-opened here.

---

*ceo-operational-awareness.md | v0.1 PROPOSAL | Genesis Holdings Warehouse | 2026-07-13*
*Authored by ceo_genesis_holdings avatar. AWAITING GUARDIAN APPROVAL (Critical Rule 3 / J.7).*
*Builds on session-close-harvest, the Conversation Graph, the chat->Beads bridge, and the morning briefing — no parallel system introduced.*
