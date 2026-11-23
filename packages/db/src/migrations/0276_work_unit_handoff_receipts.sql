ALTER TABLE "genesis_command_receipts" ADD COLUMN IF NOT EXISTS "idempotency_key" text;--> statement-breakpoint
ALTER TABLE "genesis_command_receipts" ADD COLUMN IF NOT EXISTS "recorded_at" timestamp with time zone;--> statement-breakpoint
CREATE UNIQUE INDEX IF NOT EXISTS "genesis_command_receipts_idempotency_uq" ON "genesis_command_receipts" USING btree ("company_id","idempotency_key") WHERE "idempotency_key" is not null;
