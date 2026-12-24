-- 000025_evidence_verification.sql
-- Separate "canonical checked the bytes" from "a caller asserted a hash".
--
-- Before this migration mycelium.evidence.content_hash was an unqualified
-- claim. Nothing in the schema or the code recomputed it, dereferenced uri, or
-- recorded whether anyone had checked it, so a row saying
-- uri = 's3://nothing', content_hash = sha256("pass") was indistinguishable
-- from a row canonical had verified byte for byte. A hash of bytes canonical
-- never saw is a claim, not evidence, and the Guardian verdict had no way to
-- tell the two apart.
--
-- verified is TRUE only when canonical itself hashed bytes supplied on
-- evidence/attach and they matched the recorded content_hash. Every other row —
-- including every row that existed before this migration — stays FALSE, which
-- is the honest reading: no verification happened. Verified rows cannot be
-- laundered afterwards because 000016 refuses every UPDATE on this table, so
-- the flag is write-once at insert time.
--
-- Additive only (PRD §2): two columns, each with a default. No column is
-- dropped, no existing value is rewritten, and no status or constraint changes.

ALTER TABLE mycelium.evidence
    ADD COLUMN IF NOT EXISTS verified boolean NOT NULL DEFAULT false;

COMMENT ON COLUMN mycelium.evidence.verified IS
    'True only when canonical recomputed content_hash from bytes supplied on evidence/attach and the two matched. False means the hash is an unverified caller claim. Rows are immutable (000016), so this cannot be flipped after insert.';

-- What the Guardian was shown about the evidence it cited. Recorded, never
-- enforced: ACCEPT still accepts, so acceptance semantics are unchanged; the
-- decision now says whether it was accepting checked or unchecked evidence.
ALTER TABLE mycelium.guardian_decisions
    ADD COLUMN IF NOT EXISTS evidence_verification jsonb NOT NULL DEFAULT '{}'::jsonb;

COMMENT ON COLUMN mycelium.guardian_decisions.evidence_verification IS
    'Summary of the cited evidence at verdict time: {total, verified, unverified, unverifiedIds}. Informational only.';
