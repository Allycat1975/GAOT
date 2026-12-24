# Governed node promotion — specification

Status: approved by the Guardian 2026-11-22. Not yet implemented.
Owner of implementation: VPS worker, reviewed by the planning session.

## Why this exists

`approve_nodes.py` flipped `status:` in place with no evidence trail and was
deliberately retired: it bypassed the review ledger, the Beads decision event,
hash-bound source checks and index reconciliation. Its own header says so.

1,412 nodes were written by the 2026-11-22 harvest with `status: pending-approval`
and the Guardian has approved them. There is currently no governed tool that
records that approval. This spec defines it.

## Non-goals

- No merging of near-duplicate nodes. Separate decision, separate pass.
- No editing of node bodies.
- No touching of `harvest_queue/` contents or receipts.
- No deletion of anything, ever. Promotion is a status change plus evidence.

## Inputs

- `--graph-dir` — the conversation graph root (contains decisions/, context/,
  insights/, methods/, lessons/ and CONVERSATION_GRAPH_INDEX.md)
- `--reviewer` — required, non-empty; recorded verbatim
- `--limit N` — optional; process at most N nodes
- `--apply` — absent means dry run. Dry run is the default and must be safe.

## Outputs

1. **Status change only.** For each node file, the single frontmatter line
   `status: pending-approval` becomes `status: approved`. Every other byte of
   the file is untouched.
2. **Receipt append.** One JSON line per node to
   `<graph-dir>/.approval_receipts.jsonl`:
   `{"node": "<folder>/<slug>.md", "sha256_before": "...", "sha256_after": "...",
     "reviewer": "...", "approved_at": "<ISO-8601 UTC>", "tool": "promote_nodes.py"}`
3. **Beads decision event.** One session per run via
   `_warehouse/tools/system_health/beads_session_store`:
   `create_session(beads_root, "kg-promote-<run-hash>", "knowledge-graph-promotion",
   reviewer, max_messages=2)` → `append_message(...)` with the run summary →
   `close_session(..., "completed")`.
4. **Index reconciliation.** Run
   `_warehouse/tools/conversation_graph/check_index_sync.ps1` after the writes.
   The run is not complete until it exits 0. If it exits 1, report the drift and
   still record the receipts — the promotions happened, the index did not.

## Behaviour

- **Idempotent.** A node already at `status: approved` is skipped and not
  re-receipted. A second run over the same graph changes nothing.
- **Fail closed on the unfamiliar.** A node with no `status:` line, an
  unparseable frontmatter block, or a value other than `pending-approval` is
  reported in the run summary and left alone.
- **Order.** Deterministic: folder order (decisions, context, insights, methods,
  lessons), then slug alphabetical, so two runs sort identically.
- **Summary to stdout.** Counts: candidates found, promoted, skipped-already,
  reported-unfamiliar, plus the receipt path and the index-gate exit code.

## Acceptance tests

Run in this order; all four must pass before the Guardian sees a result.

1. **Dry run is inert.** Hash every node file, run without `--apply`, hash again.
   Zero files changed, zero receipt lines written.
2. **One node, full trail.** `--limit 1 --apply`. Then verify: status is
   `approved`; every other byte identical to the pre-run hash except that line;
   one receipt line exists with matching before/after hashes; a Beads session with
   status `completed` exists; `check_index_sync.ps1` exits 0.
3. **Idempotent.** Immediately re-run `--limit 1 --apply`. Zero promotions,
   zero new receipt lines.
4. **Unfamiliar file is refused.** Copy a node, strip its `status:` line, run.
   The copy is reported as unfamiliar and left byte-identical.

## Where it must run

The graph lives at
`C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\conversation_graph`
on the laptop. The VPS has no copy of this repository (checked: no
`/root/genesis_holdings`, no Hermes install). So the script must execute where
the data is.

Resolution: the VPS worker writes and tests the script against a fixture graph
it builds itself. The laptop then runs the reviewed script against the real
graph, dry run first. That keeps implementation off this session without
pretending the VPS can reach the data.

## Estimated size

80–110 lines of Python, no new dependencies, reusing
`beads_session_store` and `check_index_sync.ps1` as they already exist.
