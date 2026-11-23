CREATE TABLE "mycelium_observations" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"company_id" uuid NOT NULL,
	"correlation_id" text NOT NULL,
	"idempotency_key" text NOT NULL,
	"url" text NOT NULL,
	"title" text,
	"status_code" integer,
	"captured_at" timestamp with time zone NOT NULL,
	"artifacts" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "mycelium_observations" ADD CONSTRAINT "mycelium_observations_company_id_companies_id_fk" FOREIGN KEY ("company_id") REFERENCES "public"."companies"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE UNIQUE INDEX "mycelium_observations_idempotency_uq" ON "mycelium_observations" USING btree ("company_id","idempotency_key");--> statement-breakpoint
CREATE INDEX "mycelium_observations_company_captured_idx" ON "mycelium_observations" USING btree ("company_id","captured_at");--> statement-breakpoint
CREATE INDEX "mycelium_observations_correlation_idx" ON "mycelium_observations" USING btree ("company_id","correlation_id");--> statement-breakpoint
CREATE TABLE "mycelium_capability_registry_versions" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"version" integer NOT NULL,
	"status" text NOT NULL,
	"capabilities" jsonb NOT NULL,
	"activated_at" timestamp with time zone DEFAULT now() NOT NULL,
	"retired_at" timestamp with time zone,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX "mycelium_capability_registry_versions_version_uq" ON "mycelium_capability_registry_versions" USING btree ("version");--> statement-breakpoint
CREATE UNIQUE INDEX "mycelium_capability_registry_versions_single_active_uq" ON "mycelium_capability_registry_versions" USING btree ("status") WHERE "mycelium_capability_registry_versions"."status" = 'active';--> statement-breakpoint
INSERT INTO "mycelium_capability_registry_versions" ("version", "status", "capabilities")
VALUES (
	1,
	'active',
	'[
		{
			"capability": "gaot-work-unit-dispatch",
			"capabilityClass": "dispatch",
			"supportedActions": ["publish"],
			"requiresAuthority": true,
			"healthState": "healthy",
			"observationEligible": true
		},
		{
			"capability": "gaot-browser-observation",
			"capabilityClass": "observation",
			"supportedActions": ["observe"],
			"requiresAuthority": true,
			"healthState": "healthy",
			"observationEligible": true
		},
		{
			"capability": "gaot-mycelium-preview",
			"capabilityClass": "gaot_preview",
			"supportedActions": ["intent_preview"],
			"requiresAuthority": false,
			"healthState": "healthy",
			"observationEligible": false
		}
	]'::jsonb
);
