---
skill: conversation-harvester
version: 1.2
created: 2026-06-16
tier: warehouse
trigger: "When the Guardian wants to extract knowledge from a Claude Code session into the Conversation Knowledge Graph"
inputs:
  - harvested_session_text: "Output of harvest.ps1 — the cleaned GUARDIAN/CLAUDE conversation text"
  - workspace: "Which Genesis workspace this session belongs to (genesis_holdings | agora | lex | ip_access | temenos)"
  - session_uuid: "The UUID of the source session file"
outputs:
  - knowledge_nodes: "One markdown file per knowledge atom, written to the correct subfolder in _warehouse/knowledge/conversation_graph/"
  - index_entries: "Lines to add to CONVERSATION_GRAPH_INDEX.md tables"
token_budget: 8000
---

# CONVERSATION HARVESTER SKILL

## What This Skill Does
Reads a Claude Code conversation session (extracted by harvest.ps1) and:
1. Identifies knowledge atoms — decisions, context, insights, methods, lessons
2. Creates structured markdown nodes in `_warehouse/knowledge/conversation_graph/`
3. Returns index entries for `CONVERSATION_GRAPH_INDEX.md`

## When to Use
- After any major Guardian decision session
- Monthly sweep of all new sessions
- When a specific session is known to contain important decisions or context

---

## THIS DISCIPLINE APPLIES EVEN WHEN YOU ARE NOT RUNNING /harvest (added 2026-07-29)

Any avatar — CEO/company avatars included, not just an explicit `/harvest` invocation — that is about
to create a new file directly under
`_warehouse/knowledge/conversation_graph/{decisions,context,insights,methods,lessons}/` during normal
work must still do Step 1 first: read `CONVERSATION_GRAPH_INDEX.md` and grep the relevant folder for a
node already covering the same fact. Update that node in place, or write the new one with an explicit
note on why it's genuinely distinct. Skipping this because "it's not a harvest" is exactly how an
18-node `pkb-*` portfolio layer got written straight to disk, un-deduped, on 23-24/07/2026 — and is one
source of the 5+ near-duplicate node clusters already in the graph (some with 6 copies of the same
fact). A real-time hook now also flags unindexed writes immediately (Protocol 1, 2026-07-29) — treat
that as the backstop that catches you if you forget, not as a reason to skip the search yourself. This
rule is also stated in `_warehouse/processes/ceo-session-boot.md` (Rule B) so avatars see it before they
act, not only when they open this skill.

---

## STEP 1 — SET CONTEXT

Read before extracting:
- `_warehouse/knowledge/conversation_graph/CONVERSATION_GRAPH_INDEX.md` — understand what already exists (avoid duplicates)
- `_warehouse/knowledge/conversation_graph/` folder listing — see existing nodes

---

## STEP 2 — IDENTIFY KNOWLEDGE ATOMS

Read the harvested session text and identify all knowledge atoms. A knowledge atom is:

**DECISION:** A choice made between alternatives that will affect future behaviour.
Signs: "approved", "resolved", "decided", "let's go with", "I choose", "confirmed"

**CONTEXT:** Background information established that future sessions will need.
Signs: market data, company state, relationships between entities, historical facts

**INSIGHT:** A novel conclusion that changes how something should be approached.
Signs: "the key insight is", "what this means is", "the reason this matters", surprising findings

**METHOD:** A workflow, framework, or process that was validated or developed.
Signs: a sequence of steps described, a framework named, a process documented

**LESSON:** Something that worked or didn't work — failure or success pattern.
Signs: "what we learned", "this failed because", "this worked because", corrections made

**NOT a knowledge atom:**
- Routine file operations (read this file, write this content)
- Session housekeeping (loading context, checking state)
- Conversational pleasantries
- Anything already in the existing index

---

## STEP 3 — EVALUATE EACH ATOM

For each candidate atom, score:
- **Strength (1–10):** How important is this for future avatar sessions?
  - 10: Every relevant avatar must know this before acting
  - 8-9: High value — load before relevant sessions
  - 6-7: Useful reference
  - 4-5: Specific context, limited relevance
  - <4: Skip — not worth a node
- **Relevance:** Which avatar types would benefit? (ceo_genesis_holdings, board_ip_specialist, etc.)
- **Workspace:** Which project was this session in?

Only create nodes with strength ≥ 6.

---

## STEP 4 — CREATE NODE FILES

For each atom with strength ≥ 6, create a file:

**File path:** `_warehouse/knowledge/conversation_graph/[type]/[slug-name].md`

**Slug naming:** lowercase-hyphenated, descriptive, ≤50 chars

**File format (required exactly):**
```
---
name: [slug]
type: [decision | context | insight | method | lesson]
tags: [comma, separated, relevant, terms]
relevance: [avatar-slugs]
strength: [1-10]
date: [YYYY-MM-DD from session timestamp or closest known date]
source-session: [session-uuid]
workspace: [genesis_holdings | agora | lex | ip_access | temenos]
status: [resolved | open | active | foundational | superseded]
related: [[node-slug-1]], [[node-slug-2]]
---

# [Node Title]

## [Section 1]
[Structured content]

## [Section 2]
[Structured content]
```

**Content requirements:**
- Be specific — names, numbers, dates, file paths where known
- Be concise — target 150–400 words per node (fits in Layer 3 context budget)
- No vague generalisations — "TRUSTI uses ZK proofs" is not useful; "TRUSTI uses gnark circuits for ZK Wall Proof, planned Phase 5 with TRUSTI (LEX D.5 decision, 2026-06-04)" is useful
- Cross-reference with [[node-slug]] to nodes that add context

---

## STEP 5 — GENERATE INDEX ENTRIES

For each new node, generate the table row to add to the appropriate section of `CONVERSATION_GRAPH_INDEX.md`:

```
| [Node Title](type/slug.md) | Hook sentence | Status/Workspace | Strength |
```

Hook sentence: ≤12 words that tell a new reader exactly what this node contains.

---

## STEP 6 — WRITE FILES AND UPDATE INDEX

1. Write each node file to its folder
2. Update `CONVERSATION_GRAPH_INDEX.md`:
   - Add table rows to the correct section
   - Increment `sessions_harvested` counter in frontmatter
   - Add entry to Update Log: `- YYYY-MM-DD [conversation-harvester]: [N] nodes extracted from session [uuid]`

---

## STEP 7 — RUN THE INDEX/FILESYSTEM SYNC GATE (mandatory, no exceptions)

Every node written to disk in Step 6 MUST have a real index entry. This has failed silently at
least three times (16/07/2026, 23–24/07/2026, 29/07/2026 — "3X IS UNACCEPTABLE" per the Guardian)
because the write and the index update were two separate manual steps and one got skipped or
half-done. Do not trust that Step 6 was done correctly — verify it:

```powershell
cd "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\conversation_graph"
.\check_index_sync.ps1
```

- Enumerates every `.md` file under `decisions/`, `context/`, `insights/`, `methods/`, `lessons/`
  and confirms each is discoverable from `CONVERSATION_GRAPH_INDEX.md` (a direct table link, or
  named inside a linked sub-index file such as `pkb-INDEX.md`).
- Flags the inverse problem too — index rows pointing at files that don't exist.
- Flags a `total_nodes` frontmatter mismatch against the true on-disk count.
- Exit 0 = clean. Exit 1 = drift found, with a `⚠️ FAIL` banner and a specific file list.

**If it reports drift you just introduced, fix it before finishing this skill invocation** (add
the missing row, or correct the count) rather than leaving it for the next person to catch. If it
reports pre-existing drift unrelated to this session's new nodes, do not silently patch someone
else's history — surface it in your report to the Guardian per Critical Rule 4.

This check is also wired into `/harvest` (Convert pass, Step 6) and runs additively at the end of
`batch-harvest.ps1` (Extract stage) as a standing sanity check, so it is not solely dependent on
this skill being invoked correctly.

---

## QUALITY CHECKS

Before completing:
- [ ] No node duplicates an existing node (check index first)
- [ ] All node slugs are unique
- [ ] All frontmatter fields populated
- [ ] All node bodies are specific (names, numbers, dates) not generic
- [ ] Index entries added to correct sections
- [ ] Update Log entry added
- [ ] `check_index_sync.ps1` run and clean (or its drift explicitly reported, Step 7)

---

## EXAMPLE INVOCATION

Guardian says: "Extract knowledge from the Board Session 001 session."

1. Run: `.\harvest.ps1 -SessionPath "~\.claude\projects\...\bee59640-27f6-4f91-80df-d01e1dbf160b.jsonl" -OutputPath harvest_board001.txt`
2. Read `harvest_board001.txt`
3. Load this skill (SKILL.md)
4. Run Steps 1–7 (Step 7 = `check_index_sync.ps1`, mandatory)
5. Submit new nodes to Guardian for approval (J.7), including the sync-check result

---

*conversation-harvester SKILL.md | v1.2 | Genesis Holdings | 2026-07-29 (added Step 7 — index/filesystem sync gate; added applies-outside-/harvest discipline note)*
