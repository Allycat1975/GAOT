---
name: factory-copies-oss-code-2026-10-27
type: decision
tags: [factory, gaot-harness, oss, vendoring, licence, software-factory, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform]
strength: 10
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
---

# Factory takes the code from the open-source projects — copy, don't buy

## Ruling

Guardian, 2026-10-27, answering "does Genesis build the factory, adopt Warp Factories, or hybrid?":

> "every single thing that we need out of these open source projects - so its copy the code - take whatever we need"

Build. Take the code. The six named sources are all permissively licensed (MIT or Apache-2.0) and are to be vendored and ported, not merely studied:

| Source | Licence | What we take |
|---|---|---|
| `humanlayer/agentcontrolplane` | Apache-2.0 | durable task state machine, tool-call as first-class object, denial-as-tool-result, idempotent child-task delegation |
| `earendil-works/pi` `packages/durable` | MIT | `Storage.commit(writes, adopt)`, effect sandwich, per-tool replay policy, steer/follow-up inbox, child-task ownership |
| `mattpocock/sandcastle` | MIT | sandbox provider handle, three-hook contract with fixed ordering, worktree lifecycle, branch strategies |
| `cursor/plugins` `pstack` | MIT | playbook dispatch, verbatim-seeded todo list, per-role model table |
| `mattpocock/agent-rules-books` | MIT | 15 rule sets in mini/nano/full tiers |
| `mattpocock/evalite` | MIT | the evals harness for scoring |

Warp Factories is **not** in the list and cannot be: its factory product is hosted and is not open source. Its published JSON Schemas and OpenAPI spec are the specification to conform to, not code to copy.

## Consequence

Vendored under `genesis_holdings/_vendor/`, pinned by commit SHA, with a per-project acquisition manifest. Porting target is GAOT/the factory control plane; the originals stay as read-only reference so a future audit can diff our port against the source.
