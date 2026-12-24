---
name: corpus-legacy-verdict-tier-2026-10-27
type: decision
tags: [gaot, verification, corpus, ledger, keying, evidence, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform, security_auditor]
strength: 9
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
binds:
  - _warehouse/tools/gaot1/verify_run.py::verify_manifest
related: [[root-of-trust-chain-plus-provider-2026-10-27]], [[a-control-tests-a-property-not-a-spelling-2026-10-27]], [[rulings-must-be-findable-in-code-2026-10-27]]
---

# The corpus gets a third verdict: `verified_unkeyed_legacy`

## Ruling

Guardian, 2026-10-27: **approved.** Once the ledger chain became HMAC-keyed, every run that
predated the key collapsed into the same `ok=false` as a tampered chain. 108 non-dry runs with
a ledger returned one identical verdict, so the field stopped carrying information exactly
where the corpus is used as evidence.

A verification result now names one of four things:

| `verdict` | Meaning | `tamper_evidence` |
|---|---|---|
| `verified` | consistent **and** keyed | true |
| `verified_unkeyed_legacy` | consistent, never keyed, predates the key | **false** |
| `failed` | the chain failed, or a substantive contract check failed | false |
| `dry_run` | no completion claimed; the chain checks still applied | n/a |

`ok=false` is reserved for a chain that failed or a run that failed its contract. The legacy
tier is reachable **only** through the explicit archive lever (`GAOT_LEDGER_LEGACY_OK=1`);
without it the chain does not validate at all and remains the named refusal `chain_unkeyed`.

## What it is, and what it is not

A legacy tier says: **these bytes are internally consistent and nobody can vouch for them.**
Anyone with write access can recompute an unkeyed chain from genesis, so the tier is not
evidence of tampering *or* of honesty — it is evidence of consistency and nothing more. That is
why `tamper_evidence` is a separate field rather than being folded into `ok`: a consumer that
reads only `ok` cannot tell the two apart, and a consumer that reads `tamper_evidence` cannot
mistake them.

The stronger witnesses remain unbuilt: the ICP canister is approved and **not deployed**, and
`verify_run.py` does not yet consult the anchor at all. Until it does, no run is
tamper-evident, keyed or not.

## Measured effect, 2026-10-27

| | Before | After |
|---|---|---|
| 108 non-dry runs with a ledger, archive lever on | 108 identical `failed` | **54 `verified_unkeyed_legacy`**, 54 `failed` |
| The 54 failures | indistinguishable | `run.no_completed_unaided_unit` — nothing completed, a real finding |

Verified by `conformance_gaot1` check `P0-10 a legacy chain is a named tier, not a failure`
(red first: `KeyError: 'verdict'`), suite 64/64.

## The defect the fixture hid

The tier passed its synthetic test and fired on **zero** real runs on the first attempt: a
historical run has no `manifest.at_start.json`, so the verifier fell back to the *out*
manifest and reported `run.manifest_fingerprint_match` against a document the recorded
fingerprint never described. That is the same "control that can never pass" defect one layer
down — and it is why a control must be run against real data before it is believed, not only
against a fixture built by the same hand.

For a legacy chain that binding is now declared **unverifiable**
(`manifest_start_absent_legacy`) rather than reported as a mismatch it cannot substantiate.

## Honest scope

- This does not retroactively make 54 runs trustworthy. It makes them **legible**.
- A run that fails its per-unit artefact contract still fails, in either tier.
- The tier is a reading aid, not a reprieve: nothing in it should be cited as proof that a
  historical run did what its manifest says.
