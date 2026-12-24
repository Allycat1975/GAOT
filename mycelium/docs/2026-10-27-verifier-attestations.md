# Evidence attestations — the registered verifier trust root

**Issued:** 27 October 2026 · **Status:** shipped (migration `000027`) · **Authorises:** option (iii) of
`docs/2026-10-26-evidence-integrity-decision.md` · **Scope:** the canonical service (`MYCI Company`).
**One outstanding approval:** a Critic role *version* carrying `evidence.attest` (see §7).

---

## 1. What this is, in one paragraph

Canonical never holds artefact bytes and never dereferences a uri, so it cannot verify evidence on its
own and this change does not pretend otherwise. Instead, a **registered party that already holds the
bytes** — the Critic, the harness's own storage, a CI job — hashes them and submits a **detached
ed25519 signature** over a canonical string naming the evidence. Canonical verifies that signature
against a public key the Guardian registered, records the assertion **append-only**, and can then
prove *who* said it and that the statement has not been altered since. The Guardian's summary is
computed from those attestations.

`mycelium.evidence.verified` keeps its `000025` meaning exactly: *canonical recomputed this digest
from bytes it was given*. An attestation is a different fact — *a named key asserted these bytes hash
to this digest at this instant* — and the two are never conflated. The verdict records both counts.

## 2. The canonical signed payload — normative

```
v1|<organisationId>|<runId>|<workUnitId>|<artefactKind>|<contentHash>|<signedAt>
```

Seven positional fields, single `|`, no escaping, no JSON, no trailing newline. UTF-8 bytes; the
signature is over those bytes exactly.

| Field | Form | Notes |
|---|---|---|
| `v1` | literal | Version tag. Any change to field order or membership MUST take a new tag, so an old signature can never be reinterpreted. |
| `organisationId` | uuid | The tenant the attestation is filed in. |
| `runId` | uuid | The run the evidence is attached to. |
| `workUnitId` | uuid | The unit that owns the evidence. |
| `artefactKind` | one of `EVIDENCE_KINDS` | `MANIFEST`, `LEDGER`, `RATIONALE`, `ARTIFACT`, `VERIFIER_REPORT`, `PROVIDER_RECEIPT`, `OTHER`. |
| `contentHash` | 64 lowercase hex | **Lowercased** before signing. |
| `signedAt` | ISO-8601 instant | **Normalised** to `new Date(x).toISOString()` → `YYYY-MM-DDTHH:mm:ss.sssZ`. Sign the normalised value, never the string you sent. |

A field that would contain `|` is refused, not escaped: two encodings of one statement is how
signature schemes drift. `buildAttestationPayload` in
`packages/mycelium-control-plane/src/harness-rules.ts` is the only implementation; it is what the
server builds and what a verifier must reproduce.

What the signature binds: one tenant, one run, one work unit, one artefact kind, one digest, one
instant. What it does **not** bind: the `uri` (canonical never dereferences one), the byte length, and
any claim that the bytes are *sufficient* — that remains a Critic and Guardian judgement.

`mycelium.evidence_attestations.signed_payload_hash` is `sha256(payload)` in hex: the fingerprint of
the statement, never of the signature.

## 3. The command

`POST /v1/commands/verifier/attest`

```json
{
  "organisationId": "…",
  "runId": "…",
  "workUnitId": "…",
  "artefactKind": "MANIFEST",
  "contentHash": "8f9c…aa99",
  "signature": "<base64, 64-byte detached ed25519 signature>",
  "signedAt": "2026-10-27T00:00:00.000Z"
}
```

- **No `verifierId` field.** The signer *is* the authenticated actor (`requestedBy` comes from the
  access token, as on every command). Canonical loads that actor's ACTIVE key. A caller cannot speak
  under another party's identity without that party's private key, and a signature cannot be filed
  against the wrong verifier.
- **No `Idempotency-Key` required.** The unique constraint is the idempotency:
  `(organisation_id, run_id, artefact_kind, content_hash, verifier_id)`. A retry inserts nothing,
  writes no event, and returns the existing row with `idempotentReplay: true`.
- Governance: governed type `mycelium.verifier.attest` → policy semantic `AttestEvidence` →
  capability `evidence.attest`, AGENT actors only.
- The evidence must already be attached. The composite foreign key
  `(organisation_id, run_id, artefact_kind, content_hash) → mycelium.evidence` enforces it, and a
  `409 attestation_target_missing` says so in words rather than as a constraint violation.

### Refusals

| Status | `error` | When |
|---|---|---|
| 403 | `verifier_not_registered` | No key is registered for this actor; or its only key is REVOKED; or the registered key is unparseable / not ed25519 (a registration defect, fails shut). |
| 403 | `attestation_signature_invalid` | The signature does not verify over the canonical payload with the registered key. Also covers malformed base64 and any length other than 64 bytes — a retry with the same body can never succeed. |
| 409 | `command_precondition_failed` | `artefactKind` outside `EVIDENCE_KINDS`, non-hex hash, unparseable `signedAt`, `signedAt` more than 300 s in the future, non-AGENT actor, or `attestation_target_missing`. |
| 403 | `command_denied` | The role version does not grant `evidence.attest` (§7). |

Revocation is **forward-looking**: revoking a key stops new attestations and leaves every existing one
readable. That is the authorised reading (decision paper §6.2) and it is what makes the table
append-only rather than mutable history.

## 4. The three summary states the Guardian now sees

`guardian_decisions.evidence_verification`, the `mycelium.guardian.verdict-recorded` payload, and the
verdict receipt now carry:

```json
{
  "total": 4,
  "verified": 2,          // (a) attached AND hash-matched by canonical (000025)
  "unverified": 2,
  "unverifiedIds": ["e2", "e4"],
  "attested": 2,          // (b) attached AND attested by a registered verifier (000027)
  "unattested": 2,        // (c) attached with no attestation at all
  "unattestedIds": ["e3", "e4"]
}
```

- `attested + unattested = total` — this is the only partition.
- `verified` **overlaps** it: a row can be hash-matched by canonical and never attested (e3), or
  attested for bytes canonical never saw (e2), or both (e1).
- `attested` counts any attestation row for the cited `(run, kind, contentHash)`, regardless of the
  key's *current* status: revocation is forward-looking, so a historical attestation still stands.
- `requireVerifiedEvidence` still reads `verified` only. **Attestation is not a gate**, and ACCEPT
  semantics are unchanged.
- `GaotEvidenceView.attested` exposes the same fact on the read API, so a Guardian can see it *before*
  deciding rather than only in the receipt.

## 5. Registering a verifier — human authority

The whole scheme is exactly as trustworthy as the row that puts a key in `mycelium.verifier_keys`, so
that row is HUMAN authority. `packages/database/scripts/register-verifier.mjs` is the supported path:
it refuses to write unless `--human` names an ACTIVE member of the organisation, refuses a non-PEM or
non-ed25519 key, and refuses to replace a live key (revoke first).

```bash
# 1. Generate a key pair. The private key is the verifier's identity: mode 600, never committed.
pnpm --filter @genesis/database exec node scripts/register-verifier.mjs generate \
  --out-dir ./verifier-keys --name critic

# 2. Register the PUBLIC key, signed off by the Guardian (a human user id).
DATABASE_URL=postgres://… pnpm --filter @genesis/database exec node scripts/register-verifier.mjs \
  register --org <organisation-uuid> --verifier-id <agent-uuid> \
  --public-key ./verifier-keys/critic.public.pem --human <guardian-user-uuid>

# 3. Inspect, and revoke when a key must stop.
… list   --org <organisation-uuid>
… revoke --org <organisation-uuid> --verifier-id <agent-uuid> --human <guardian-user-uuid>
```

`--verifier-id` is the **actor id of the signing agent** (`requestedBy.id`), not a label: canonical
loads the key by the actor that sent the command. A key registered under a different id can never
verify anything.

### Generating a key for a test, and signing one payload

```bash
node -e '
const { generateKeyPairSync, sign, createHash } = require("node:crypto");
const { publicKey, privateKey } = generateKeyPairSync("ed25519");
const payload = [
  "v1",
  "00000000-0000-4000-8000-000000000001",   // organisationId
  "00000000-0000-4000-8000-000000000003",   // runId
  "00000000-0000-4000-8000-000000000002",   // workUnitId
  "MANIFEST",                               // artefactKind
  createHash("sha256").update("pass").digest("hex"),  // contentHash, lowercase hex
  new Date("2026-10-27T00:00:00Z").toISOString(),     // signedAt, normalised
].join("|");
console.log("payload:", payload);
console.log("public:", publicKey.export({ type: "spki", format: "pem" }).toString());
console.log("signature:", sign(null, Buffer.from(payload, "utf8"), privateKey).toString("base64"));
'
```

Feed those three values to the register command (§5) and the attest command (§3). The test suite does
exactly this per case (`packages/mycelium-control-plane/src/verifier-attestation.test.ts`) — no fixture
key is trusted anywhere.

## 6. What making attestation *mandatory* would take

It is deliberately not mandatory today: on deploy every existing row is unattested, so a mandatory gate
would block every acceptance that cites historical evidence. If the Guardian wants it, the changes are:

1. **A verdict-side gate**, mirroring `requireVerifiedEvidence`: a `requireAttestedEvidence` flag on
   `GuardianVerdict`, then — once coverage is real — make `REQUIRE_ATTESTATION` the organisation's
   default in policy, not a per-verdict flag. Roughly one extra refusal branch in
   `submitGuardianVerdict` and one line in the summary check.
2. **A backfill/coverage report** before the flag flips: `attested` for the evidence of every run that
   could still be accepted, so the gate does not strand work mid-flight.
3. **An outage answer.** With a mandatory gate, a verifier outage or a revoked key blocks *every*
   acceptance, and the Guardian keeps the authority to accept while losing the ability to. That is a
   decision about operations (who can re-key, how fast), not a code change, and it should be written
   down before the flag exists.

Nothing about `ACCEPTED`-is-Guardian-only changes in any of that.

## 7. What still needs a Guardian role-version bump

`evidence.attest` is a **seventh** capability key. Role versions are hash-pinned and the Guardian's
standing grants cover the six harness keys (`work_unit.claim`, `run.fail`, `escalation.open`,
`escalation.answer`, `evidence.attach`, `budget.reserve`). This change therefore:

- maps the command to `evidence.attest` in `packages/policy-engine/src/capability-keys.ts`
  (`ATTESTATION_CAPABILITY_KEY`, `AttestEvidence` with `requiredActorTypes: ["AGENT"]`), so the
  capability is enforced the moment a role carries it and denied — never grandfathered — until then;
- **does not mutate any role row**. A hash-pinned role version is a versioned artefact; editing one in
  place would break the pin that makes it verifiable.

Until a **new Critic role version** grants `evidence.attest`, every `verifier/attest` call is refused
with `403 command_denied` / `CAPABILITY_NOT_GRANTED`, and the Guardian's summary reports
`attested: 0` for everything. That is the intended, visible state: the trust root is wired and inert
until the grant exists.

## 8. Residual risks, stated

1. **A compromised verifier key can attest fabricated bytes for every run in the organisation**, and
   canonical will record it faithfully. This is the price of option (iii): the trust root moved from
   arithmetic to a key. Its mitigation is a short list of registered keys, human registration, and
   revocation — not more code in canonical.
2. **An attestation is point-in-time.** It says the bytes hashed to this digest at `signedAt`. Nothing
   re-checks the artefact afterwards; the object can still change at its uri (decision paper §2.1).
3. **The bytes can be wrong for the job.** A four-byte `MANIFEST` that hashes to its claim is honestly
   attested and still worthless evidence. Sufficiency stays a Critic and Guardian judgement.
4. **Revocation does not retract history.** An attestation recorded before a key was revoked still
   counts in the Guardian's summary. That is deliberate (append-only), and it means a key compromised
   *before* revocation leaves no signature canonical will disown.
5. **First writer wins per verifier.** The unique tuple means a verifier cannot amend its own
   attestation; a corrected statement is a new row only if the digest changed.
