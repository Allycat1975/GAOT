---
name: session-close-harvest
type: process
version: 1.2
created: 2026-06-23
updated: 2026-08-11
guardian_approval: required (J.7)
applies_to: ALL Genesis workspaces — genesis_holdings, agora, lex, ip_access, temenos, and all brand/company nodes
frequency: ANY point in a session when triggered — not only at close
---

# KNOWLEDGE HARVEST PROTOCOL

## STEP 0 - PROVE GRAPH CURRENCY BEFORE CLAIMING IT

Before saying the graph is "current", "up to date", or "fully harvested", run the
Conversation Graph Currency Check:

- `_warehouse/processes/conversation-graph-currency-check.md`

If unprocessed files remain in `harvest_queue/`, say the graph is `USEFUL BUT NOT CURRENT`.
If `check_index_sync.ps1` fails, say the graph is `DRIFTING` and fix index parity before relying on
new nodes.
## (Mid-session checkpoints + session close)

Knowledge capture runs at any point in a session — not only on close. Most sessions never formally close. Capture when it happens, not when it ends.

**Why this matters:** The Guardian's context — the decisions made, the insights reached, the methods discovered — is the most valuable asset in the Genesis System. Sessions get interrupted, abandoned, or drift. If capture only happens at close, it rarely happens. This process makes knowledge capture available on-demand and automatically after significant moments.

---

## HOW TO TRIGGER (any of these works)

**Guardian keyword triggers** — say any of these at any point in any session:
- `checkpoint` — run a knowledge capture right now
- `harvest` — same
- `update graph` — same
- `log this` — same

**Automatic triggers** — Claude runs a capture without being asked when:
- A Guardian decision is confirmed or resolved
- A significant deliverable is completed (file written, spec approved, build milestone reached)
- A new person, institution, or market is added to the intelligence map
- A strategy or thesis is established or reversed

**Session close** — still runs at the end of any substantive session, but is now the fallback, not the primary trigger.

---

## TRIGGER CONDITIONS (what counts as "substantive")

Run this process when ANY of the following occurred since the last checkpoint:
- A Guardian decision was made or confirmed
- A new company, product, or initiative was scoped or approved
- A strategy, thesis, or position was established
- A new tool, skill, workflow, or avatar was created
- A method or technique was discovered that worked (or failed)
- A key piece of external intelligence was established (people, institutions, markets)
- An arXiv paper reached a new stage
- A build milestone was reached

If the session was purely administrative with no substantive content — skip.

---

## STEP 1 — SURFACE THE KNOWLEDGE (works mid-session OR at close)

Claude captures from conversation memory — no script needed for mid-session. Use this format every time:

```
KNOWLEDGE CHECKPOINT
[MID-SESSION | SESSION CLOSE] — [DATE] — [WORKSPACE]

DECISIONS MADE (since last checkpoint):
- [Decision ID if applicable + what was decided + rationale]

WHAT WAS BUILT / PRODUCED:
- [Files created, specs written, scripts built, avatars created, etc.]
- ⇒ EACH produced deliverable ALSO becomes a row (status PRODUCED) in the owning CEO's ledger
  `_inventory/<ceo>_INVENTORY.md` — per `ceo-operational-awareness.md` §4.2. Production noted here
  but NOT landed in an owned inventory is the exact gap that lets work be built-and-missed. Route by
  who the work is FOR (not where it was typed): see the workspace→CEO map in that process §4.3.

WHAT WAS DISCOVERED / LEARNED:
- [Insights, market intelligence, method validations, competitive signals]

HOW WE DID IT (tips for anyone running a similar session later):
- [Non-obvious methods, prompt patterns, sequencing that worked]

PEOPLE / INSTITUTIONS ADDED TO MAP:
- [New contacts, updated intel on existing contacts]

WHAT'S STILL OPEN:
- [Decisions deferred, work in progress, blockers not yet resolved]

SUGGESTED GRAPH NODES:
- [Type: DECISION/CONTEXT/INSIGHT/METHOD/LESSON | name-slug | 1-line description]
```

**Mid-session:** Claude writes this to the conversation output. Guardian reads it. No file I/O required.
**Session close:** Claude additionally writes nodes to `_warehouse/knowledge/conversation_graph/` and runs Step 2.

---

## STEP 2 — RUN HARVEST SCRIPT (session close only)

```powershell
# Run from any terminal with access to the genesis_holdings workspace
.\genesis_holdings\_warehouse\tools\conversation_graph\harvest.ps1 `
    -ProjectPath "C:\Users\Laurien\.claude\projects\c--Users-Laurien-Downloads-genesis-holdings" `
    -MinLines 50
```

For other workspaces, substitute the correct project path:
- AGORA/SOUK: `c--Users-Laurien-Downloads-AGORA`
- LEX: `c--Users-Laurien-Downloads-JVC-Paperclip-Company`
- IP ACCESS: `c--Users-Laurien-Downloads-Pheromind-IP-ACCESS-1-6-2025`
- Temenos: `c--Users-Laurien-Downloads-Temenos-Platform`

---

## STEP 3 — EXTRACT KNOWLEDGE NODES

Load `_warehouse/skills/conversation-harvester/SKILL.md` and pass the harvest output as input. The skill extracts structured knowledge atoms.

For the current session (no need to run harvest.ps1 — Claude has direct session access):
- Identify the 2–5 highest-value knowledge atoms from the session
- Create node files in `_warehouse/knowledge/conversation_graph/` using the node schema
- Add pointer rows to `CONVERSATION_GRAPH_INDEX.md`

---

## STEP 4 — SUBMIT FOR GUARDIAN APPROVAL

Per J.7 (Warehouse update authority = Guardian only), new nodes are flagged as `status: pending-approval` until the Guardian confirms. The CEO Genesis Holdings notes pending nodes at the start of the next session.

---

## CROSS-WORKSPACE APPLICATION

This process applies to ALL Genesis workspaces. Each workspace's CLAUDE.md or CONTEXT.md contains a reference to this process. The central knowledge graph lives at:

```
genesis_holdings/_warehouse/knowledge/conversation_graph/
```

All workspaces write to this single graph — the Guardian can see ALL sessions across the portfolio in one place.

**Workspace CONTEXT.md reference format (add to each domain):**

```markdown
## SESSION CLOSE — REQUIRED
At the end of every substantive session, run the Session Close Harvest Protocol.
Process: `genesis_holdings/_warehouse/processes/session-close-harvest.md`
Graph: `genesis_holdings/_warehouse/knowledge/conversation_graph/`
```

---

## WHAT GOOD NODES LOOK LIKE

**DECISION node (example):**
```yaml
---
name: genie-g1-build-approved
type: decision
tags: [genie, build, guardian-decision]
relevance: [ceo_genesis_holdings, ceo_startup_specialist]
strength: 9
date: 2026-06-23
workspace: genesis_holdings
status: resolved
---
G-1 resolved: GENIE build approved. Phase 1 (7 days) to begin immediately.
Guardian approved Railway hosting (G-2). Xairu as Tenant #1 confirmed.
```

**INSIGHT node (example):**
```yaml
---
name: genie-as-ecosystem-front-door
type: insight
tags: [genie, strategy, ecosystem]
relevance: [ceo_genesis_holdings]
strength: 9
date: 2026-06-23
workspace: genesis_holdings
status: resolved
---
GENIE is not a standalone product — it is the front door to the entire Genesis ecosystem.
Every Tenant who uses GENIE is a potential journey into IP ACCESS, TRUSTI, SOUK, and W{ZAR{X}}.
The Mentor Layer (Phase 4) is the strategic differentiator, not the chat interface.
```

---

*session-close-harvest.md | v1.0 | Warehouse Process | 2026-06-23*
*Guardian approval required before this process is authoritative (J.7)*
*Retroactively applies to all Genesis workspaces as of 2026-06-23*
