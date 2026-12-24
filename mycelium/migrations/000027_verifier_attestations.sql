-- 000027_verifier_attestations.sql
-- Evidence trust root: registered ed25519 verifiers and append-only signed
-- attestations.
--
-- Decision: docs/2026-10-26-evidence-integrity-decision.md, option (iii).
--
-- What this adds and what it deliberately does not:
--
--   canonical stays a receipt ledger. It does not fetch, store or re-read
--   artefact bytes (that is option (i)/(ii), not authorised here). Instead a
--   named party that already holds the bytes — the Critic, the harness's own
--   storage, a CI job — hashes them and submits a detached ed25519 signature
--   over a canonical string naming the evidence. Canonical verifies that
--   signature against a key the Guardian registered, records the assertion
--   append-only, and from then on can prove *who* said it and that the
--   statement has not been altered since.
--
--   `mycelium.evidence.verified` is untouched and keeps its 000025 meaning
--   (canonical hashed bytes it was given). An attestation is a second,
--   weaker-in-kind and stronger-in-attribution fact, and the two are never
--   conflated: the Guardian verdict records both counts.
--
-- Trust root, stated plainly: a compromised verifier key can attest a MATCH
-- for fabricated bytes across every run in the organisation and canonical will
-- record it faithfully. That is the price of (iii) as authorised, not a defect
-- of this migration. Revocation is forward-looking: revoking a key stops new
-- attestations and leaves every existing one readable, because the table is
-- append-only and history is the point.
--
-- Additive only (PRD §2): two new tables, two triggers, RLS. No existing table,
-- column, constraint or row is changed.

-- ---------------------------------------------------------------------------
-- 1. The verifier register
-- ---------------------------------------------------------------------------
-- `verifier_id` is the identity the attestation is filed under. Canonical
-- derives it from the authenticated command actor (`requestedBy.id`), so a
-- caller cannot assert somebody else's identity: the name is not trusted, the
-- signature is. A verifier may hold several keys over time (rotation); at most
-- one of them is ACTIVE, and only the ACTIVE one may verify a new attestation.
CREATE TABLE mycelium.verifier_keys (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    verifier_id text NOT NULL CHECK (length(trim(verifier_id)) BETWEEN 1 AND 200),
    public_key_pem text NOT NULL CHECK (public_key_pem LIKE '-----BEGIN PUBLIC KEY-----%'),
    algorithm text NOT NULL DEFAULT 'ed25519' CHECK (algorithm = 'ed25519'),
    status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED')),
    -- Who admitted this key to the trust root. Registration is human authority
    -- (the Guardian registers the verifier); SYSTEM exists for an operator-run
    -- seed where no human row is available, and the registration script refuses
    -- to use it.
    registered_by_actor_type text NOT NULL CHECK (registered_by_actor_type IN ('HUMAN', 'SYSTEM')),
    registered_by_actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    CONSTRAINT verifier_keys_revocation_stamp CHECK ((status = 'REVOKED') = (revoked_at IS NOT NULL)),
    -- The composite key the attestation table references, so a tenant can never
    -- file an attestation against another tenant's verifier.
    CONSTRAINT verifier_keys_org_verifier_id UNIQUE (organisation_id, verifier_id, id)
);

COMMENT ON TABLE mycelium.verifier_keys IS
    'Registered ed25519 public keys. One ACTIVE key per (organisation, verifier); revocation is forward-looking and never rewrites history.';
COMMENT ON COLUMN mycelium.verifier_keys.verifier_id IS
    'The attestation identity, derived by canonical from the authenticated signer actor id. Not a caller claim.';

-- At most one ACTIVE key per verifier, so "the key that verifies" is never
-- ambiguous. Rotation is: revoke the old row, insert a new one.
CREATE UNIQUE INDEX verifier_keys_one_active
    ON mycelium.verifier_keys (organisation_id, verifier_id)
    WHERE status = 'ACTIVE';

-- A revoked key is a tombstone: status may move ACTIVE -> REVOKED once, and
-- nothing else on the row may change afterwards (the public key must never be
-- silently swapped under a verifier id that already attested).
CREATE FUNCTION mycelium.enforce_verifier_key_lifecycle()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'REVOKED' THEN
        RAISE EXCEPTION 'a REVOKED verifier key is final';
    END IF;
    IF NEW.public_key_pem <> OLD.public_key_pem
        OR NEW.verifier_id <> OLD.verifier_id
        OR NEW.algorithm <> OLD.algorithm
        OR NEW.organisation_id <> OLD.organisation_id THEN
        RAISE EXCEPTION 'a verifier key may only be revoked, never re-keyed in place';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER mycelium_verifier_key_lifecycle
BEFORE UPDATE ON mycelium.verifier_keys
FOR EACH ROW EXECUTE FUNCTION mycelium.enforce_verifier_key_lifecycle();

-- ---------------------------------------------------------------------------
-- 2. The attestations
-- ---------------------------------------------------------------------------
-- One row per (tenant, run, artefact kind, content hash, verifier). That tuple
-- is the idempotency key: re-submitting the same attestation returns the row
-- that already exists instead of creating a second one, so a harness retry can
-- never inflate the Guardian's count.
--
-- The composite foreign key is the integrity guarantee that matters: an
-- attestation can only exist for an evidence row that was actually attached.
-- Canonical cannot check that the bytes are real, so at minimum it refuses to
-- record an assertion about bytes nobody attached.
CREATE TABLE mycelium.evidence_attestations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    run_id uuid NOT NULL REFERENCES mycelium.runs(id) ON DELETE RESTRICT,
    work_unit_id uuid NOT NULL REFERENCES mycelium.work_units(id) ON DELETE RESTRICT,
    artefact_kind text NOT NULL CHECK (length(trim(artefact_kind)) BETWEEN 1 AND 100),
    content_hash text NOT NULL CHECK (content_hash ~ '^[a-f0-9]{64}$'),
    verifier_id text NOT NULL,
    verifier_key_id uuid NOT NULL REFERENCES mycelium.verifier_keys(id) ON DELETE RESTRICT,
    -- The signed statement: { canonicalPayload, signedAt, signatureEncoding,
    -- verifierId, verifierKeyId, submittedByActorType, submittedByActorId }.
    payload jsonb NOT NULL,
    -- Detached ed25519 signature, standard base64.
    signature text NOT NULL CHECK (length(trim(signature)) > 0),
    -- sha256 of the canonical signed payload (never of the signature).
    signed_payload_hash text NOT NULL CHECK (signed_payload_hash ~ '^[a-f0-9]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT evidence_attestations_once
        UNIQUE (organisation_id, run_id, artefact_kind, content_hash, verifier_id),
    CONSTRAINT evidence_attestations_verifier_fk
        FOREIGN KEY (organisation_id, verifier_id, verifier_key_id)
        REFERENCES mycelium.verifier_keys (organisation_id, verifier_id, id)
        ON DELETE RESTRICT,
    -- The evidence row this asserts. `evidence_run_kind_content_uq` (000023) is
    -- the referenced unique index.
    CONSTRAINT evidence_attestations_evidence_fk
        FOREIGN KEY (organisation_id, run_id, artefact_kind, content_hash)
        REFERENCES mycelium.evidence (organisation_id, run_id, kind, content_hash)
        ON DELETE RESTRICT
);

COMMENT ON TABLE mycelium.evidence_attestations IS
    'Append-only signed assertions by a registered verifier that an attached artefact hashes to the recorded content_hash. Canonical verifies the signature; it never verifies the bytes.';
COMMENT ON COLUMN mycelium.evidence_attestations.signed_payload_hash IS
    'SHA-256 (hex) of the exact canonical payload the verifier signed: v1|org|run|workUnit|kind|contentHash|signedAt.';

CREATE INDEX evidence_attestations_lookup
    ON mycelium.evidence_attestations (organisation_id, run_id, content_hash);

-- 000016's shape, for the same reason: an attestation that can be edited is not
-- an attestation. Revocation adds a key status, it never rewrites a signature.
CREATE FUNCTION mycelium.enforce_attestation_immutability()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Evidence attestations are append-only';
END;
$$;

CREATE TRIGGER mycelium_attestation_immutable
BEFORE UPDATE OR DELETE ON mycelium.evidence_attestations
FOR EACH ROW EXECUTE FUNCTION mycelium.enforce_attestation_immutability();

-- The evidence row the attestation names must be the same work unit the command
-- declared. The foreign key proves run + kind + hash exist in this tenant; this
-- proves they belong to the unit the attestation claims.
CREATE FUNCTION mycelium.enforce_attestation_work_unit()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE evidence_unit uuid;
BEGIN
    SELECT work_unit_id INTO evidence_unit
    FROM mycelium.evidence
    WHERE organisation_id = NEW.organisation_id
      AND run_id = NEW.run_id
      AND kind = NEW.artefact_kind
      AND content_hash = NEW.content_hash;

    IF evidence_unit IS NULL THEN
        RAISE EXCEPTION 'attestation names evidence that is not attached';
    END IF;
    IF evidence_unit <> NEW.work_unit_id THEN
        RAISE EXCEPTION 'attestation work unit does not own the attested evidence';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER mycelium_attestation_work_unit
BEFORE INSERT ON mycelium.evidence_attestations
FOR EACH ROW EXECUTE FUNCTION mycelium.enforce_attestation_work_unit();

-- ---------------------------------------------------------------------------
-- 3. Tenant isolation (000022's pattern, stated per table)
-- ---------------------------------------------------------------------------
ALTER TABLE mycelium.verifier_keys ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON mycelium.verifier_keys
USING (organisation_id = current_organisation_id())
WITH CHECK (organisation_id = current_organisation_id());

ALTER TABLE mycelium.evidence_attestations ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON mycelium.evidence_attestations
USING (organisation_id = current_organisation_id())
WITH CHECK (organisation_id = current_organisation_id());
