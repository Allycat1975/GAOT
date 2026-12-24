-- 000021_mycelium_tool_gateway_provenance.sql
-- Durable replay protection and exact R3 Guardian approval evidence.

CREATE TABLE mycelium.tool_authorisation_nonces (
    nonce text PRIMARY KEY CHECK (length(trim(nonce)) >= 16),
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE mycelium.evidence
    ADD COLUMN metadata jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX mycelium_tool_nonces_expiry_idx
    ON mycelium.tool_authorisation_nonces (expires_at);
