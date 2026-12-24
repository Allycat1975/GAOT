# Pending oracle tests — NOT implemented, named here rather than deleted

These six modules were written on 2026-10-27 by a reviewer-driven fix wave that was
**interrupted mid-flight** (the delegation stalled for 6h20m and was killed). They import an
API that does not exist yet. They are excluded from `unittest discover` so the live suite
stays readable, and they are listed here so nobody mistakes the green suite for a finished
panel.

**Live suite: 241 tests OK** (226 pre-existing + 15 new `test_anchor.py`, which passes).

## What each module demands, and what is missing

| Module | Tests | Missing |
|---|---|---|
| `test_compose.py` | 15 | `factory/oracle/compose.py` entirely: `Judge(provider, model_id, model)`, `CompositionError`, `panel_for_run(run_dir, judges=..., pre_anchor=...)` returning an object with `.run_id`, `.run_id_evidence`, `.context`, `.oracles`, `.composition`, `.run()`. |
| `test_vendors.py` | 9 | Vendor/family normalisation in `panel.py`. Today the judge≠producer block is `provider.strip().lower() == producer_provider`, so `deepseek-ai`, `deepseek/deepseek-chat` and `ollama-cloud/deepseek-v4.1-flash` all survive as "different vendors". |
| `test_producer.py` | 6 | Type validation of `context["producer"]`. `panel.py:162` copies `model_id` verbatim, so a MagicMock makes `json.dumps(result.to_dict())` raise while the decision is `pass`. |
| `test_identity_gates.py` | 11 | Two contract rules: reject a non-null `model` when `oracle_class == "deterministic"`, and recompute the body digest at admission. Both are defeated today by a self-declared class and by any signature string that is not literally the digest. |
| `test_pre_anchor_grant.py` | 11 | A `pre_anchor` grant object (approver, expiry, target scope) replacing the single context boolean, which currently waives BOTH the identity gate and the judge≠producer block with no record. |
| `test_cli_bundle.py` | 10 | `factory/oracle/cli.py`: writes a signed verdict bundle plus an anchor over the bundle digest. Today no module in the package writes a verdict anywhere. |

## What already landed from that wave

- `anchor.py` — the anchor authority. Signature verification, receipt verification, and the
  receipt-to-ledger binding. It closes the blocking gap the 2026-10-27 review named: an
  `identity.anchored` claim is now verified against key material outside the verdict, and a
  verdict edited after signing is refused. **`test_anchor.py`: 15/15.**

## The order these should be built in

1. `compose.py` — nothing else can be exercised without it, and it is where three of the four
   defeats lived (run_id derived two ways, no signer supplied, acceptance case never run).
2. Vendor normalisation — the hard block the Guardian ruled on.
3. Identity gates, then the `pre_anchor` grant.
4. `cli.py` — needs `anchor.py` (done) and `compose.py`.

Note that `compose.py` requires changes inside `correctness.py` (it takes its run id from the
directory name while the other three oracles read the manifest) and `adversarial.py` (the
completion-gate attack must become attemptable, or the known-good run can never reach `pass`).
That is a design task, not plumbing, which is why it was not rushed to make a suite green.
