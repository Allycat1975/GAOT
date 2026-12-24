---
name: a-control-tests-a-property-not-a-spelling-2026-10-27
type: decision
tags: [gaot, p0, adversarial-review, controls, fail-closed, guardian-ruling, review-gate]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform, security_auditor]
strength: 9
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
related: [[rulings-must-be-findable-in-code-2026-10-27]], [[root-of-trust-chain-plus-provider-2026-10-27]], [[graph-is-advisory-code-is-record-2026-10-27]]
---

# A control tests a property, not a spelling — P0 is not mergeable

## Ruling

The Guardian's standing rule is that an independent adversarial review must pass before any
commit. On 2026-10-27 it did not: four reviewers returned FAIL and the integration reviewer
returned `DO_NOT_COMMIT`. **P0 was not committed.** The rule held, which is the point of the
rule.

Out of that review, a general ruling on how controls are written here:

> **A control must test a property. A control that tests a spelling is a bypass with a
> signature.**

Three of the five blocking findings were the same mistake in different clothes:

| Control | What it tested | What it should test |
|---|---|---|
| Boundary refusal | `boundary == repo_root` (equality) | `repo_root in boundary.parents` (containment) — so `../sibling` was admitted and wrote outside the repo |
| Producer independence | `provider.lower() == producer.lower()` | vendor/family identity — so `deepseek-ai`, `deepseek/deepseek-chat` and `ollama-cloud/deepseek-v4.1-flash` all judged DeepSeek's work |
| Verdict admissibility | `identity.anchored is True` (a boolean the verdict writes about itself) | a signature verified against a key outside the verdict — so `signature: "signed-ok"` was admitted |

A fourth control could never fire at all: the manifest fingerprint compared a hash against a
file the runner rewrote afterwards, so it failed 100% of runs with the same message it would
use for real tampering. **A control whose only observed state is refuse is untested, not
strict** — it must be run against a known-good case and required to pass.

The fifth is a control feeding a classifier that cannot tell a quotation from a statement: a
real `ESCALATE:` beside a quoted example became `invalid_escalation`, and the Guardian received
neither the question nor the work.

## The seam lesson (second instance)

Two suites were green at 45/45 and 26/26 while the runner built no anchor, recorded no intent
and discarded the capture receipt. The library's four tamper defences were closed in the
library and open in the kernel. The cause was structural, not careless: the files had three
different owners and were rewritten in parallel with disjoint scopes, so nobody's tests could
observe a connection that did not exist.

**Consequence:** a seam gets its own check that names the call, not the callee. Four source-level
checks were added, red at 45/49 first, green only because the wiring exists.

## What survived the review, by execution

The substantive floor (`Done.`, ×10, boilerplate, padded tables refused), blanket-glob bypass
(22 spellings, all refused or provably inert), same-length rewrite with `mtime_ns` restored
caught as `CONTENT_DRIFT`, first-writer-wins (`stale_pre_existing`, zero-byte write), the
`role.select` demotion with the licence gate intact, the HMAC primitive itself (reordering,
middle-entry deletion, first-entry rewrite all `chain_tampered`), capture limits named
correctly, and ordering/crash semantics proven by a real mid-run crash.

## What remains open after P0

- The ICP canister does not exist. `CanisterAnchor` raises `NotConfigured`. A local anchor is a
  second **file**, not a second **party**, and every record says so.
- The anchor is opt-in: with run-dir write access, no key and `GAOT_LEDGER_LEGACY_OK=1`, the
  original forgery reproduces end to end. The second witness must become mandatory for resume.
- `verify_run.py` never consults an anchor, so "two independent witnesses" is not enforced where
  completion is decided.
- The oracle panel has no production composer; `genuine_run` does not reach `pass`.
- Mid-unit resume is intent-recorded only. A unit cut off mid-write still has to be rolled back
  from quarantine or re-run deliberately.

## Evidence

`wayfinder/genesis-factory/evidence/ADVERSARIAL_REVIEW_P0_2026-10-27.md` — the verdict, the five
blockers with `file:line`, everything that held, and the corpus consequence (109 non-dry runs
now fail, 282 dry runs pass vacuously).

**This node binds no source line.** It governs how controls are written, not one control site;
the binding it justifies is enforced by the review gate, and a `binds:` entry would assert a
location that does not exist. Recorded here rather than in chat, per the Guardian's rule that
rulings are knowledge-graph nodes.
