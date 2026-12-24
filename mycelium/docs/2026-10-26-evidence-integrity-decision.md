# Evidence integrity — what canonical can verify, and what it must not pretend

**Issued:** 26 October 2026 · **Status:** decision required (Guardian) · **Scope:** the canonical
service (`MYCI Company`) only.
**Trigger:** the executed attack recorded by the critic in this programme — claim a unit, start a run
under a legitimate authority manifest, `evidence/attach` with `uri: "s3://nothing"` and
`contentHash: sha256("pass")`, and a Critic PASS plus a Guardian ACCEPT follow.
**Companion:** `docs/2026-10-26-harness-contract-prd.md` §3.5 (the command this amends).

---

## 1. The finding, stated exactly

`evidence/attach` validated organisation and work unit and nothing else (`postgres-store.ts:950–956`
at the time of the finding; `1277–1310` now). There was no caller check, no lease check, no run
status check, and — in the whole repository — no place that recomputed a hash, and no place that
dereferenced a uri. `submitGuardianVerdict` checked that cited evidence belonged to the reviewed
work unit and run, and then accepted.

So the entire chain was internally consistent and externally empty:

| Step | What canonical recorded | What was true |
|---|---|---|
| `work-unit/claim` | agent C holds the lease | true |
| `run/start` | run R is RUNNING under C's authority manifest | true |
| `evidence/attach` | evidence E: `run_id = R`, `kind = MANIFEST`, `uri = s3://nothing`, `content_hash = sha256("pass")` | the row was well-formed; the artefact did not exist |
| `critic/review` | PASS on R | the Critic looked at a hash, not at bytes |
| `guardian/verdict` | ACCEPT, `evidence_ids = [E]` | the unit became `ACCEPTED` |

Nothing in that sequence is a bug in isolation. The defect is that canonical could not *tell*, and
therefore the Guardian could not be shown, the difference between "someone says these are the bytes"
and "these are the bytes". The invariant "`ACCEPTED` is reachable only through `guardian/verdict`"
held the whole time. It was simply an invariant about *who* accepts with no statement about *what
they were shown*.

## 2. What canonical can verify today

Shipped in this change (migration `000025`, `harness-rules.ts`, `postgres-store.ts`):

1. **Who may write evidence onto a run** — `assertEvidenceAttachmentAuthority`
   (`harness-rules.ts:202`). Run `RUNNING`: an `AGENT` holding the live lease, the unit's assigned
   worker, or the run's own executor. Run terminal: only the actor that ran it. Run `QUEUED`:
   nobody. The run row is locked, then the work unit, before the decision, so the status and lease
   cannot move between the decision and the insert (`postgres-store.ts:1290–1305`).
2. **Whether the hash describes bytes canonical actually held** — `verifyEvidenceContent`
   (`harness-rules.ts:272`). If the caller sends `contentBase64`, canonical decodes it, recomputes
   SHA-256, and refuses a mismatch (`evidence_content_hash_mismatch`), a byte-count contradiction
   (`evidence_bytes_mismatch`), and non-canonical base64 (trailing bits are refused, because a
   lenient decoder would let `"AB=="` be "verified" as `"AA=="`). Only then is the row
   `verified = true`.
3. **That the flag cannot be laundered afterwards** — `mycelium.evidence` rows are frozen by
   `000016`'s `enforce_evidence_immutability` trigger, so `verified` is write-once at insert.
   `scripts/validate-migrations.mjs` now proves both the `false` default and the refusal of
   `UPDATE … SET verified = true`.
4. **What the Guardian is shown** — `submitGuardianVerdict` reads `verified` for every cited row and
   records `{total, verified, unverified, unverifiedIds}` on the decision
   (`guardian_decisions.evidence_verification`), in the `mycelium.guardian.verdict-recorded` payload,
   and in the receipt (`postgres-store.ts:723–750`). `requireVerifiedEvidence` is an opt-in refusal;
   ACCEPT semantics are unchanged. The read port now exposes `verified` on `GaotEvidenceView`, so a
   Guardian can see it *before* deciding.

### 2.1 What none of that proves

This is the part that must not be glossed over. `verified = true` means **canonical hashed a payload
the caller handed it and the digest matched the caller's own claim**. It does not mean:

- **the artefact exists.** The uri is never dereferenced. `verified = true` can sit on
  `s3://nothing`;
- **the bytes are the artefact.** A four-byte file called `MANIFEST` is "verified" if it hashes to
  what the caller claimed. The attack of §1 still *works* if the attacker sends
  `contentBase64: "cGFzcw=="`: it will be `verified = true`, and it will still be worthless
  evidence. Verification removes the fabricated-hash failure mode. It cannot remove the
  wrong-bytes-for-the-job failure mode;
- **the bytes are sufficient evidence for the work.** That judgement is the Critic's and the
  Guardian's, and no schema can make it;
- **the object is unchanged since attach.** Nothing re-reads the uri, then or later.

Part A therefore raises the floor from "any agent, any claim" to "the party that ran the work, and
the hash is arithmetically what it says". Whether that floor is high enough to accept on is exactly
the decision this paper asks for, and the three options differ only in *who is allowed to verify
bytes* — canonical, a fetcher it runs, or a third party.

## 3. The invariant at stake

`ACCEPTED` is reachable only through `guardian/verdict` (harness PRD constraint 4, enforced in
`postgres-store.ts:731` and by the `000020` trigger). Three things can be true of that invariant, and
they are not the same:

| Reading | Holds today? |
|---|---|
| Only a Guardian decision can move a unit to `ACCEPTED` | yes, mechanically |
| The Guardian is shown which of the cited evidence canonical checked | yes (Part A) |
| The Guardian accepts only evidence whose bytes someone actually checked | **no** — `verified` may be `false`, and ACCEPT still accepts |

The gap between row 2 and row 3 is the decision. Closing it requires an answer to "who verifies",
because canonical cannot verify bytes it does not have.

## 4. Three options

All three keep `ACCEPTED` Guardian-only. They differ in where the bytes live at verification time,
and therefore in what the Guardian's ACCEPT actually rests on.

### (i) Canonical stores the artefact bytes and verifies on write

`evidence/attach` carries the bytes; canonical writes them to storage it owns, recomputes the digest
over what it stored (not over what it received), and issues the uri itself. `verified` becomes a
statement about bytes canonical can re-read at any time, which is the only version of "verified" that
survives the passage of time.

- **Proves:** the bytes exist, are retrievable by canonical, and are the bytes the digest describes —
  today and in five years.
- **Costs:** canonical becomes a blob store. Retention, encryption at rest, per-tenant quota, backup
  volume, and a read endpoint with its own RLS and capability. Worse: `000016` refuses every `DELETE`
  on `mycelium.evidence`, so storing bytes in that blast radius means either unbounded growth or a
  retention mechanism that carves an exception into the immutability guarantee — and a deletion
  obligation (GDPR/DSAR) now collides with evidence permanence. Every artefact also travels through
  the command API, so payload size becomes a product constraint.
- **Invariant:** strengthened, and this is its attraction: the Guardian's ACCEPT can rest on bytes
  canonical holds. It also makes the Guardian's decision dependent on canonical being the storage
  service, which is a different failure domain from the ledger.
- **Exact change:**
  ```sql
  -- next free migration number (000027 at the time of writing)
  create table mycelium.evidence_blobs (
      evidence_id   uuid primary key references mycelium.evidence(id) on delete restrict,
      organisation_id uuid not null references org.organisations(id) on delete restrict,
      media_type    text not null check (length(trim(media_type)) between 1 and 255),
      byte_length   integer not null check (byte_length > 0),
      sha256        text not null check (sha256 ~ '^[a-f0-9]{64}$'),
      body          bytea not null,          -- or storage_key text for canonical-owned object storage
      stored_at     timestamptz not null default now()
  );
  alter table mycelium.evidence_blobs enable row level security;  -- tenant_isolation, as 000022
  ```
  `evidence.uri` becomes a server-issued `canonical://evidence/<id>` instead of a caller claim
  (`evidence/attach` stops accepting `uri` or accepts it only as a label). `contentBase64` becomes
  **required**; `bytes`, when supplied, must equal the measured length. New read route
  `GET /v1/evidence/:id/content` with capability `evidence.read_content`.

### (ii) Canonical dereferences the uri through a registered fetcher and verifies

`evidence/attach` (or an asynchronous verification step) fetches the object through a registered,
allowlisted fetcher — `s3://` with the org's own credentials, `https://` through an egress proxy —
recomputes the digest, and only then marks it verified.

- **Proves:** the object existed at the uri, byte for byte, at the time of the fetch. Stronger than
  (i) in one respect (it is the *real* artefact) and weaker in another (point-in-time only).
- **Costs:** canonical acquires egress credentials and a URL parser on the trust boundary — SSRF,
  credential custody, DNS rebinding, redirect chains, and per-scheme fetcher code. Verification
  becomes asynchronous with respect to `evidence/attach`, so a Guardian can verdict before the fetch
  completes; because evidence rows are immutable, `verified` cannot go `false → true` afterwards, so
  the flag stops being authoritative and becomes a cache. And the object can change after the fetch
  unless object versioning/object-lock is pinned and the version id recorded.
- **Invariant:** the Guardian's ACCEPT rests on a fetch canonical performed itself, but on a state of
  the world canonical cannot re-check; a verification can be true at 09:00 and false at 10:00 with no
  record that anything changed.
- **Exact change:**
  ```sql
  -- next free migration number (000027 at the time of writing)
  create table mycelium.evidence_fetchers (
      id uuid primary key default gen_random_uuid(),
      organisation_id uuid not null references org.organisations(id) on delete restrict,
      scheme text not null check (scheme in ('s3','https')),
      base_uri text not null,
      credential_ref text not null,                       -- secret manager key, never the secret
      max_bytes integer not null check (max_bytes between 1 and 67108864),
      status text not null check (status in ('ACTIVE','REVOKED')),
      created_at timestamptz not null default now(),
      unique (organisation_id, scheme)
  );
  create table mycelium.evidence_verifications (
      id uuid primary key default gen_random_uuid(),
      organisation_id uuid not null references org.organisations(id) on delete restrict,
      evidence_id uuid not null references mycelium.evidence(id) on delete restrict,
      method text not null check (method in ('CANONICAL_FETCH')),
      outcome text not null check (outcome in ('MATCH','MISMATCH','UNREACHABLE','TOO_LARGE')),
      observed_sha256 text, byte_length integer, object_version text,
      details jsonb not null default '{}'::jsonb,
      verified_at timestamptz not null default now(),
      unique (evidence_id)
  );
  ```
  `evidence.verified` stops being authoritative; the Guardian reads `evidence LEFT JOIN
  evidence_verifications WHERE outcome = 'MATCH'`. New command `evidence/verify` (capability
  `evidence.verify`) to request (re-)verification, plus a fetcher registry admin surface. The
  `contentBase64` path stays as the synchronous fast path for small artefacts.

### (iii) Canonical remains a receipt ledger; a separate verifier is authoritative

Canonical stores claims, plus **signed attestations about them**. A verifier that already holds the
bytes — the harness's own storage, a CI job, or the Critic's tooling — hashes them and submits a
detached signature over `(evidence_id, content_hash, byte_length, observed_at)`. Canonical verifies
the signature against a registered key, records the attestation append-only, and the Guardian's
summary is computed from attestations, not from canonical's own flag.

- **Proves:** a named, registered party with the bytes asserted, under its own key, that the artefact
  hashes to the claimed digest. Canonical can prove *who* said it and that the statement has not been
  altered since.
- **Costs — and this is the honest price to the invariant:** canonical can never check the assertion.
  `verified` stops being something canonical knows and becomes something canonical *witnessed*. The
  trust root moves from arithmetic to a key. A compromised verifier can attest MATCH for fabricated
  bytes across every run in the organisation, and canonical will record it faithfully — the single
  point of trust replaces many weak individual claims. Operationally, if `requireVerifiedEvidence`
  later becomes mandatory for ACCEPT, then a verifier outage or a revoked key **blocks every
  acceptance**: the Guardian keeps the authority to accept but loses the ability to, which is the
  invariant quietly changing hands. Conversely, keeping the gate opt-in leaves the original hole
  open, merely better labelled.
- **Invariant:** unchanged in form, narrowed in substance. "Only a Guardian verdict accepts" remains
  true; "the Guardian accepts only what was actually verified" becomes "the Guardian accepts what a
  registered third party asserted". That is a real downgrade and it must be authorised as one, not
  discovered later.
- **Exact change:**
  ```sql
  -- next free migration number (000027 at the time of writing)
  create table mycelium.verifiers (
      id uuid primary key default gen_random_uuid(),
      organisation_id uuid not null references org.organisations(id) on delete restrict,
      actor_id uuid not null,                             -- the AGENT that signs
      name text not null,
      public_key text not null,                           -- ed25519, base64url
      algorithm text not null check (algorithm = 'ed25519'),
      status text not null check (status in ('ACTIVE','REVOKED')),
      created_at timestamptz not null default now(),
      unique (organisation_id, name)
  );
  create table mycelium.evidence_verifications (
      id uuid primary key default gen_random_uuid(),
      organisation_id uuid not null references org.organisations(id) on delete restrict,
      evidence_id uuid not null references mycelium.evidence(id) on delete restrict,
      verifier_id uuid not null references mycelium.verifiers(id),
      method text not null check (method in ('EXTERNAL_ATTESTATION')),
      outcome text not null check (outcome in ('MATCH','MISMATCH')),
      content_hash text not null check (content_hash ~ '^[a-f0-9]{64}$'),
      byte_length integer not null check (byte_length >= 0),
      object_version text,
      attestation text not null,
      observed_at timestamptz not null,
      recorded_at timestamptz not null default now(),
      unique (evidence_id, verifier_id)
  );
  ```
  New command `evidence/attest` — `SubmitEvidenceAttestationCommand { organisationId, evidenceId,
  outcome, contentHash, byteLength, objectVersion?, observedAt, signature }` — with its own governed
  type `mycelium.evidence.attest` and capability `evidence.attest`, restricted to an `AGENT` whose
  `actor_id` is the `verifiers.actor_id` for the signing key, and to a verifier whose `actor_id` is
  **not** `runs.worker_id` for that evidence's run (independence, mirroring the Critic rule). The
  signature is verified inside the transaction, against `verifiers.public_key`. `evidence/verdict`
  keeps its shape; the summary is computed by joining `evidence_verifications`.

## 5. Recommendation

**Take (iii), with (ii) as a bounded follow-up, and do not take (i) unless the product decides
evidence must be canonical-resident.**

Reasoning:

1. **It is the only option that does not widen canonical's blast radius.** (i) adds a blob store and
   a retention problem that directly contradicts the `000016` immutability trigger; (ii) adds egress
   credentials and a URL parser to the control plane. The whole claim of this service is that it is
   the smallest possible trusted core: a ledger with authority rules. A verifier holding a key does
   not change that; a verifier inside canonical does.
2. **It fits the actors that already exist.** This architecture already requires an independent
   Critic PASS before acceptance (`000020`). Verification is the Critic's tool, not a new party:
   "independent" already means "not the executor", which is precisely the property an attestation
   needs. No new role, no new actor type, no new secret class in canonical.
3. **It respects evidence immutability instead of fighting it.** Attestations are new append-only
   rows referencing an immutable evidence row — the same shape `memory_records` already uses to link
   to evidence. Options (i) and (ii) both need `verified` to change after insert, which `000016`
   forbids; they would either weaken the trigger or leave the column as a cache that reads like a
   fact.
4. **It keeps the Guardian deciding.** The summary becomes "3 of 4 cited rows carry a valid
   attestation from a non-executor verifier, keyed to verifier V, at T" — a statement canonical can
   vouch for the authenticity of. That is more useful to a Guardian than a boolean canonical made up
   about bytes it never saw.
5. **It is deployable in steps.** Ship the verifier migration + `evidence/attest`; the summary goes from "0 of N
   verified" to "N of N attested" as the verifier starts attesting. `requireVerifiedEvidence` stays
   opt-in until attestation coverage is real, so no acceptance path breaks on the day of deploy.

What would change the recommendation: a requirement that evidence be **readable from canonical years
later** for audit or legal retention — only (i) survives the artefact being deleted at its origin. Or
a harness that cannot run a verifier at all — then (ii), with a strict scheme allowlist and object
version pinning, is the only remaining real check, and its point-in-time nature must be recorded in
the decision, not assumed away.

## 6. What I need authorised

This is a Guardian decision, so nothing below is being taken silently. Part A is already shipped and
is defensible on its own; items 1–5 are not.

1. **The direction.** (iii) as above, or an explicit choice of (i) or (ii) with its costs accepted.
   This determines the verifier migration, a new command, and a policy-engine capability — not a code cleanup.
2. **Trust-root sign-off for (iii).** A registered ed25519 verifier key is a new root of trust in the
   acceptance path. Needed: who may register a verifier, whether revocation invalidates historical
   attestations (I would say no — append-only, revocation is forward-looking), and whether the
   verifier must be a distinct actor from both the executor and the Critic.
3. **The gate's severity.** Whether `requireVerifiedEvidence` becomes mandatory for `ACCEPT` once
   attestations exist. Making it mandatory is the only thing that actually closes the finding; it
   also means a verifier outage blocks acceptance. I will not choose that for you.
4. **If (i) instead:** approval for canonical-owned blob storage plus a retention/deletion policy
   that reconciles data-deletion obligations with `000016`. **If (ii) instead:** approval for egress
   credentials, a scheme allowlist, an SSRF review, and object-version pinning.
5. **Acceptance of the residual in §2.1.** No option in this paper makes `verified` mean "this
   evidence was sufficient". That stays a Critic and Guardian judgement. Signing off on ACCEPTED
   is signing off on that.

## 7. Residual risks accepted by Part A

Recorded so they are not rediscovered as surprises:

1. **A verified hash is not verified evidence.** A four-byte `MANIFEST` that hashes to its claim is
   `verified = true` and still worthless. The floor is "the hash is honest", not "the work is done".
2. **`run/complete`'s evidence row is always `verified = false`** (`postgres-store.ts:496`) — the
   completing worker has no bytes path on that command. A `requireVerifiedEvidence` verdict over a
   run that recorded its only evidence at completion is therefore refused. Deliberate: the honest
   answer. Closing it needs `CompleteWorkUnitRunCommand.evidence.contentBase64`, i.e. the same
   contract change on a second command.
3. **Assigned-worker breadth.** A unit dispatched to worker W lets W attach to a run another agent is
   executing. It mirrors `run/fail`'s existing rule and is bounded to the same unit, but it is wider
   than "the executor".
4. **First writer wins on `(org, run, kind, content_hash)`.** An authorised party can take a hash
   slot with an unverified row; the immutable row then keeps `verified = false` for that artefact
   forever, because `verified` cannot be raised later. Since only parties entitled to the run can
   write at all, this is self-sabotage rather than cross-tenant forgery — but it is a real way to
   make an honest artefact permanently unattested until (iii) exists.
5. **No identity fencing on the lease.** `evidence/attach` checks the lease *holder*, not the lease
   *token* that E1 added to `run/start`, `run/fail` and `escalation/open`. Adding `leaseToken` to
   `AttachEvidenceCommand` and calling `assertLeaseToken(..., "evidence/attach")` closes it; it is a
   one-line command change and is **not** in Part A because it changes the wire contract.
6. **Nothing is re-checked.** An artefact can be replaced at its uri after attach and no record
   exists that it ever differed. That is what (ii) and (iii) exist to fix, and it is why (iii)'s
   `observed_at` is part of the signed payload.

---

## Appendix — what shipped (Part A)

| Change | Where |
|---|---|
| `000025_evidence_verification.sql`: `evidence.verified boolean not null default false`, `guardian_decisions.evidence_verification jsonb not null default '{}'` | `migrations/000025_evidence_verification.sql` |
| Who may attach evidence (lease / assigned worker / executor; terminal → executor only; QUEUED → nobody) | `harness-rules.ts:202` — `assertEvidenceAttachmentAuthority` |
| Run locked, then unit, then authority, before the replay lookup | `postgres-store.ts:1290–1305` |
| Server-side hash recompute, mismatch refusal, canonical-base64 strictness, unverified basis recorded | `harness-rules.ts:243–318`; `postgres-store.ts:1278–1284`, `1330–1337` |
| `verified` on the evidence row, in `metadata.verification`, in the `evidence.attached` payload, and on the receipt | `postgres-store.ts:1330–1394`; `ports.ts:110` |
| Guardian decision records and returns `{total, verified, unverified, unverifiedIds}`; opt-in `requireVerifiedEvidence` refusal, ACCEPT unchanged | `postgres-store.ts:723–750`; `ports.ts:116–130` |
| `contentBase64` on the wire, `requireVerifiedEvidence` on the verdict | `mycelium-contracts/src/index.ts:453`, `:131`; `service.ts:217`, `:143–146`; `http.ts:411–426`, `:349`, `:610` |
| `verified` visible to a Guardian *before* the verdict | `mycelium-contracts/src/gaot.ts:36`; `apps/mycelium-api/src/repository.ts:121` |
| Evidence that verification is write-once and defaults to false | `scripts/validate-migrations.mjs` (PGlite: every migration applied, plus 3 smoke checks) |
| The rules themselves | `packages/mycelium-control-plane/src/evidence-integrity.test.ts` (24 tests) |
