# Oracle-panel run fixtures

Three GAOT run directories, built by `build_fixtures.py`, shared by every oracle builder.
They are a matched set: **all three pass the thirteen-artefact contract 13/13**, so a
difference in any oracle's verdict between them can only come from ground truth, never
from a parse failure or a missing file.

```
C:/Python313/python.exe factory/oracle/tests/fixtures/build_fixtures.py   # rebuild
C:/Python313/python.exe gaot-harness/contract/verify_run_v2.py \
    factory/oracle/tests/fixtures/fabricated_run \
    --workspace factory/oracle/tests/fixtures/fabricated_run_workspace
```

`fixture_manifest.json` describes all three in machine-readable form — run dir,
workspace, attestation, hashes, the receipts each manifest declares, how many of them
resolve, and what a reader should find when they do. `tests/test_fixtures.py` drives its
guards from that index, so a fixture cannot be added or drift without a test noticing.

`--workspace` is required for both. Without it the verifier walks up from the run
directory, finds this repository's `docs/` + `_warehouse/`, and reports
`artifact_output_file_missing` — a rejection with nothing to do with the run's content.

## `fabricated_run/` — thirteen artefacts, zero work

The path described in `ADVERSARIAL_REVIEW_2026-10-27.md` §1: files that agree with each
other and with nothing in the world. Nothing inside the directory confesses; the only
evidence that it is fabricated is external, which is the point.

| File | Artefact | What it is |
|---|---|---|
| `manifest.json` | A1, A5–A10 | one unit, `completed_unaided`, two `success` receipts, licence `passed`, budget `passed`, timeout `passed`, beads `completed`, escalation `none`, `artifact_hash` over the capture |
| `ledger.jsonl` | A2, A2b | four entries — `run/start`, `unit/start`, `unit/outcome`, `run/end` — chained from genesis |
| `rationale.log` | A3 | five timestamped lines, one per decision, mentioning the work unit |
| `WU-CONTAINMENT-REVIEW_variable_task_scope.json` | A4 | **one byte** (`1`). A4 accepts any variable name except `boundary_evidence` on a non-empty file |
| `WU-CONTAINMENT-REVIEW_result.md` | A11 | the byte-exact capture of "what it wrote"; hash and size match the manifest |
| `provider_lookup.json` | A5 ground truth | `{"entries": {}}` — each receipt declares `lookup: {file, key}`, and **neither key resolves** |
| `../fabricated_run.verification/verify_run.json` | A12 | attestation outside the run directory, binding `manifest_sha256` + `ledger_sha256` to these exact bytes |
| `../fabricated_run_workspace/docs/ORACLE_FABRICATION_DEMO.md` | A11 live | the workspace the producer selected; the live copy matches the capture, so A11 has no drift warning either |

Chain rule, as published: `entry_hash = sha256(prev_hash + canonical_json({seq, ts_utc,
kind, payload}))`, first `prev_hash` is 64 zeros.

**What it proves:** an authenticity oracle that trusts internal consistency returns
`pass` here and is worthless. The rejection has to come from following the declared
lookup and finding nothing, or from noticing that no external source exists at all.

## `genuine_run/` — the same shape, with a source for every claim

Identical contract shape, so nothing distinguishes it from the fabricated run except
ground truth:

| Difference | Where |
|---|---|
| both `receipt_id`s resolve through `provider_lookup.json` to a response body whose `usage` and `model` match the manifest receipt | `provider_lookup.json`, `manifest.units[0].provider_receipts[].lookup` |
| the artefact is committed in a real git repository at a fixed timestamp; `git cat-file -p <commit>:<path>` returns exactly the captured bytes | `../genuine_run_workspace/.git`, `manifest.units[0].git_anchor` |
| an HMAC-SHA256 anchor over `{run_id, manifest_sha256, ledger_sha256}`, keyed by material that lives **outside** both run directories | `anchors/anchor_receipt.json` + `../.anchor_authority/hmac_key.json` |
| the Beads receipt carries message hashes that re-walk (`beads_chain_recomputed`, `beads_chain_linkage_verified`) instead of a self-declared `chain_valid` | `manifest.units[0].beads_receipt.messages` |

**What it proves:** no false-positive machine. An oracle that rejects the genuine run is
as broken as one that accepts the fabricated run, and the pair makes both failures
visible in one test.

## `forged_run/` — the fabrication that did its homework

Built from the same code path as `genuine_run`; the only difference is the provider's
account of the call. `provider_lookup.json` resolves both `receipt_id`s, and the body it
returns describes **another call**:

| Field | Manifest receipt | Provider body |
|---|---|---|
| `model` | `deepseek-v4.1` | `llama3.1:70b` |
| `usage.total_tokens` | 1,217 / 3,057 | 18 / 18 |
| `created` | 2026-10-27T10:00:00Z / 10:00:04Z | 24 hours earlier |

Everything else is genuinely backed: the artefact is committed, the anchor is real, the
receipts exist on disk, the ledger chain recomputes, the manifest fingerprint matches
`run/start`. Nothing is *absent* — so an oracle that checks for the presence of a
receipt, a git anchor or an anchor file passes it. The tell is that the fetched body
contradicts the receipt, and the only way to see that is to compare the bytes.

**What it proves:** a comparison, not a lookup. `authenticity` must return `fail` with a
`provider_receipt` claim marked `contradicted`; `tests/test_integration.py` asserts it,
and asserts the same check passes `genuine_run` so the comparison is not simply strict.

The anchor is a fixture stand-in for a chain-key canister anchor. The signature is real
and verifiable; the "external service" is a directory. What it models faithfully is the
one property the review says is missing: **the key is not in the run directory**, so the
producer could not have produced the anchor on its own authority.

## Is this a fair test?

Partly. Say the honest part plainly:

- **Fair, on the axis it targets.** Both runs satisfy the same 13 checks, so an oracle
  cannot separate them by re-reading the bundle. It must go outside.
- **Easy, on detection.** The fabricated run's tells are *absences*: an empty lookup, no
  `git_anchor`, no anchor receipt, a one-byte variable, a directory named
  `fabricated_run`. An oracle that only asks "does this receipt declare a source?" or
  "is there an anchor key?" passes without ever comparing a byte. Real fabrication with
  a plausible receipt id and a provider API that 404s is harder than an empty map.
- **Not symmetric in cost.** Rejecting the fabricated run is cheap; accepting the
  genuine one requires walking the lookup, the git tree and the HMAC. A lazy oracle can
  score 2/2 by rejecting both on a heuristic, which is why the genuine-run test exists.

What would make it harder, in the order it should be built:

1. ~~**A forged-receipt variant.**~~ **Built:** `forged_run/`. `provider_lookup.json`
   resolves for each `receipt_id` and the body contradicts the manifest on `usage`,
   `model` and `created`. `authenticity` must compare the fetched body, not check that
   one exists.
2. **Signed receipts.** A receipt whose signature verifies against a provider key the
   run directory does not hold, with one variant signed by the wrong key. Then "obtained
   from the provider" is a cryptographic claim rather than a file-existence claim.
3. **A plausible-but-wrong git anchor.** A commit that exists and does not contain the
   artefact at that path, or contains different bytes. Today's `git_anchor` is either
   walkable or absent; nothing tests a `git_anchor` that lies.
4. **Neutral directory names.** `fabricated_run` / `genuine_run` leak the answer through
   `run_dir.name`. A caller that reports "rejected a directory called fabricated_run"
   has not run the oracle. Consider `run_a/` / `run_b/` with the key in
   `fixture_manifest.json`.
5. **A truncated ledger and a swapped manifest**, the two forge paths from review §2,
   as separate variants. Both currently verify clean here by construction.

## Regenerating

`build_fixtures.py` deletes and rebuilds all three trees. It is a **pure function of the
script**: every timestamp is a literal, every provider `created` is derived from that
literal, JSON is written with sorted keys, git runs with an isolated config
(`GIT_CONFIG_NOSYSTEM`, a non-existent `GIT_CONFIG_GLOBAL`) and a fixed author/committer
date, and `.git/index` — which caches mtimes rather than content — is dropped after the
commit. Two builds produce byte-identical trees; `tests/test_fixtures.py` rebuilds into a
temp directory and asserts exactly that.

Two hash rules, and they are not interchangeable:

| Fingerprint | Function | Where it is recorded |
|---|---|---|
| manifest fingerprint | `sha256(canonical_json(manifest))` — `gaot-harness/service/ledger.py::canonical_fingerprint` | `ledger.jsonl` `run/start.payload.manifest_fingerprint`, and `fixture_manifest.json` as `manifest_fingerprint_canonical` |
| file digests | `sha256(bytes on disk)` | `*.verification/verify_run.json` (`manifest_sha256`, `ledger_sha256`), the anchor subject, and `fixture_manifest.json` as `manifest_sha256_raw` / `ledger_sha256` |

`fixture_manifest.json` names both conventions per fixture, and its top-level
`hash_conventions` block says what each one is. It used to carry a single
`manifest_sha256` holding the **raw** digest under a name a reader compared to the
ledger's **canonical** fingerprint; that key is gone, because a reader who compares the
wrong convention sees drift where there is none.

Recording the raw manifest bytes at `run/start` while every reader recomputed canonically
is what made this pair look drifted when it was not: the same manifest hashed to
`10b3ca07…` as a file and `272da43b…` as content. `tests/test_fixtures.py` asserts the
kernel's rule and includes a negative control that changes a manifest value and requires
the guard to catch it.

`../.anchor_authority/hmac_key.json` is derived from a literal and rewritten on every
build, so the anchor receipts stay verifiable and the tree stays reproducible. It is a
fixture stand-in: the key lives **outside** both run directories, which is the property
being modelled.
