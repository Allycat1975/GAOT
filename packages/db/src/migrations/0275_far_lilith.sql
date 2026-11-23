CREATE TABLE "genesis_command_receipts" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"company_id" uuid NOT NULL,
	"command_name" text NOT NULL,
	"command_route" text NOT NULL,
	"command_id" text NOT NULL,
	"canonical_version" text NOT NULL,
	"accepted_at" timestamp with time zone NOT NULL,
	"actor_type" text,
	"actor_id" text,
	"correlation_id" text,
	"receipt" jsonb NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "genesis_command_receipts" ADD CONSTRAINT "genesis_command_receipts_company_id_companies_id_fk" FOREIGN KEY ("company_id") REFERENCES "public"."companies"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE UNIQUE INDEX "genesis_command_receipts_command_uq" ON "genesis_command_receipts" USING btree ("company_id","command_id");--> statement-breakpoint
CREATE INDEX "genesis_command_receipts_company_accepted_idx" ON "genesis_command_receipts" USING btree ("company_id","accepted_at");--> statement-breakpoint
CREATE INDEX "genesis_command_receipts_correlation_idx" ON "genesis_command_receipts" USING btree ("correlation_id");