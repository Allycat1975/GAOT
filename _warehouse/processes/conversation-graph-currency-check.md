---
name: conversation-graph-currency-check
type: process
version: 1.0
created: 2026-08-11
guardian_approval: pending
applies_to: all Genesis CEO, Hermes, harvest, briefing, and Stage 05 work
---

# Conversation Graph Currency Check

Use this before any agent says the Genesis memory layer is "current", "up to date", or
"fully harvested".

## Rule

Do not claim graph currency from memory. Prove it from the queue, state file, index, and sync gate.

## Required Checks

Run or inspect:

1. `_warehouse/knowledge/conversation_graph/.harvest_state`
2. `_warehouse/knowledge/conversation_graph/harvest_queue/`
3. `_warehouse/knowledge/conversation_graph/harvest_queue/_processed/`
4. `_warehouse/knowledge/conversation_graph/CONVERSATION_GRAPH_INDEX.md`
5. `_warehouse/tools/conversation_graph/check_index_sync.ps1`

## Status Labels

- `CURRENT`: no unprocessed queue files, index sync clean, and `.harvest_state` is after the newest relevant Claude session.
- `USEFUL BUT NOT CURRENT`: graph/index are internally clean, but unprocessed queue files remain.
- `STALE`: `.harvest_state` is older than recent relevant Claude sessions.
- `DRIFTING`: index/filesystem sync check fails.
- `UNKNOWN`: any required evidence surface is missing or unreadable.

## Reporting Contract

Every currency report must include:

- latest `.harvest_state`
- number of unprocessed queue files
- newest unprocessed queue file, if any
- node count on disk
- result of `check_index_sync.ps1`
- whether Hermes handoffs are still waiting in queue

## Convert Paths

Preferred local DeepSeek path:

```powershell
python _warehouse\tools\conversation_graph\harvest_convert_ollama.py `
  --queue-dir _warehouse\knowledge\conversation_graph\harvest_queue `
  --graph-dir _warehouse\knowledge\conversation_graph
```

Legacy Anthropic path:

```powershell
python _warehouse\tools\conversation_graph\harvest_convert.py `
  --queue-dir _warehouse\knowledge\conversation_graph\harvest_queue `
  --graph-dir _warehouse\knowledge\conversation_graph
```

After any convert pass, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File `
  _warehouse\tools\conversation_graph\check_index_sync.ps1
```

## CEO Session Rule

At session start, `ceo_genesis_holdings` must treat graph currency as an evidence check, not an
assumption. If the queue is not empty, the CEO may use the graph, but must label it `USEFUL BUT NOT
CURRENT`.
