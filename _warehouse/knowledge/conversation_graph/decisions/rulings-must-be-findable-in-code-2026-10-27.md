---
name: rulings-must-be-findable-in-code-2026-10-27
type: decision
tags: [governance, audit, traceability, controls, standing-rule, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform]
strength: 9
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
---

# Rulings must be findable in the code they bind

## Ruling

Guardian, 2026-10-27, asked what stops the next audit mistaking a ratified ruling for a defect: "I don't know, it SHOULD be [findable]."

Binding controls must carry their ruling at the site of the control.

## Why

A 2026-10-27 audit with full repo access mistook an approved strength-9 ruling (`rollback-capture-always-restore-manually-2026-08-18`: capture always, restore by hand, never automatic; reinforced by `rollback-as-quarantine-move-ruling`) for a decorative control, and recommended deleting it. The ruling lived only in a markdown node; the code said nothing. The audit was wrong, and nothing in the repository could have corrected it.

This is the Guardian's own doctrine applied to rulings: *"a control that is defined but not enforced is not a control."* A ruling recorded only in prose is defined and not enforced.

## Mechanism

1. Every ratified ruling that binds a control carries a `RULING: <node-name>` marker at the control site — constant, docstring or adjacent comment.
2. A CI check fails when a marker references a node that does not exist, or a node references code that no longer exists.
3. A CI check fails when a control at strength ≥9 relevance has no marker and no exclusion entry — so an unbound control is a visible gap rather than a silent one.
4. Markers are read-only to the harness: the thing being judged may not edit its own ruling.

Consistent with [[graph-is-advisory-code-is-record-2026-10-27]] — the node is advisory about *what to do*, the marker is binding about *what this line is for*.
