/**
 * Shared RoleVersion publishing primitive.
 *
 * Role versions are immutable and hash-pinned: this module only ever INSERTs a
 * new version row, and it refuses to proceed when a row already exists at the
 * version number it would use with a different specification hash. Nothing here
 * updates `roles.role_versions.specification`.
 *
 * Publishing a version also re-points one actor's canonical authority binding:
 * the previous ACTIVE assignment is REVOKEd (kept as history) and a new ACTIVE
 * assignment names the new version. The one-active-assignment-per-actor index
 * makes revoke-then-insert the only correct order.
 */
import type { Client } from "pg";
import { roleVersionSpecSchema, SCHEMA_VERSION } from "../../../role-factory/src/schema.ts";
import { contentHash } from "../../../role-factory/src/hash.ts";

export type ActorType = "HUMAN" | "AGENT" | "SYSTEM";

export interface PublishRoleVersionInput {
  organisationId: string;
  roleKey: string;
  /** Only used when the role spec does not exist yet; an existing category is left alone. */
  category: "EXECUTIVE" | "MANAGER" | "SPECIALIST" | "REVIEWER" | "SERVICE" | "EXECUTOR";
  displayName: string;
  description: string;
  specification: unknown;
  /**
   * The exact version number this specification must occupy. When set — and the
   * batch script always sets it — an existing row at that number is either
   * reused (same hash) or refused (different hash). Publishing is therefore
   * deterministic and can never silently overwrite a pinned version.
   */
  version?: number;
  /** The human who authors and publishes the version. */
  publishedBy: { actorType: ActorType; actorId: string };
  /**
   * The actor whose authority binding is re-pointed. For an AGENT with no
   * `actorId`, the instance is created after the version exists (the instance
   * row requires a role version), so a brand-new role can be published and
   * bound in one transaction.
   */
  binding: {
    actorType: Exclude<ActorType, "SYSTEM">;
    actorId?: string;
    /** Display name used when a new AGENT instance must be created. */
    agentDisplayName?: string;
  };
}

export interface PublishRoleVersionResult {
  roleKey: string;
  roleSpecId: string;
  roleVersionId: string;
  roleVersion: number;
  actorId: string;
  specificationHash: string;
  versionAction: "created" | "reused";
  assignmentAction: "created" | "repointed" | "unchanged";
  previousRoleVersionId: string | null;
  revokedAssignmentId: string | null;
}

export async function publishRoleVersion(
  client: Client,
  input: PublishRoleVersionInput,
): Promise<PublishRoleVersionResult> {
  // Fail before touching the database, not inside it.
  const parsed = roleVersionSpecSchema.safeParse(input.specification);
  if (!parsed.success) {
    const detail = parsed.error.issues
      .map((issue) => `${issue.path.join(".") || "<root>"}: ${issue.message}`)
      .join("; ");
    throw new Error(`RoleSpec for "${input.roleKey}" is invalid: ${detail}`);
  }
  const specification = parsed.data;
  const specificationHash = contentHash(specification);

  const roleSpec = await client.query(
    `select id, category from roles.role_specs where organisation_id = $1 and role_key = $2`,
    [input.organisationId, input.roleKey],
  );
  let roleSpecId: string;
  if (roleSpec.rowCount === 0) {
    const created = await client.query(
      `insert into roles.role_specs (organisation_id, role_key, display_name, category, description)
       values ($1, $2, $3, $4, $5) returning id`,
      [
        input.organisationId,
        input.roleKey,
        input.displayName,
        input.category,
        input.description.slice(0, 400),
      ],
    );
    roleSpecId = created.rows[0].id;
  } else {
    roleSpecId = roleSpec.rows[0].id;
  }

  // Idempotency is by content and pinned by version number: re-running with an
  // unchanged spec reuses the row it already published, and an edited spec can
  // never take the same number.
  let previousRoleVersionId: string | null = null;
  const latest = await client.query(
    `select id, role_version from roles.role_versions
     where role_spec_id = $1 order by role_version desc limit 1`,
    [roleSpecId],
  );
  previousRoleVersionId = (latest.rowCount ?? 0) === 0 ? null : latest.rows[0].id;

  const targetVersion =
    input.version ?? ((latest.rowCount ?? 0) === 0 ? 1 : latest.rows[0].role_version + 1);

  if (
    input.version !== undefined &&
    (latest.rowCount ?? 0) > 0 &&
    input.version < latest.rows[0].role_version
  ) {
    throw new Error(
      `refusing to publish ${input.roleKey} v${input.version}: v${latest.rows[0].role_version} already exists; ` +
        `role versions are immutable and ordered, publish v${latest.rows[0].role_version + 1}`,
    );
  }

  const occupied = await client.query(
    `select id, specification_hash from roles.role_versions
     where role_spec_id = $1 and role_version = $2`,
    [roleSpecId, targetVersion],
  );

  let roleVersionId: string;
  let versionAction: "created" | "reused";

  if ((occupied.rowCount ?? 0) > 0 && occupied.rows[0].specification_hash === specificationHash) {
    roleVersionId = occupied.rows[0].id;
    versionAction = "reused";
  } else if ((occupied.rowCount ?? 0) > 0) {
    throw new Error(
      `refusing to overwrite: ${input.roleKey} v${targetVersion} already exists with hash ` +
        `${occupied.rows[0].specification_hash} (new hash ${specificationHash}); role versions are immutable, ` +
        `publish a new version instead`,
    );
  } else {
    const created = await client.query(
      `insert into roles.role_versions
         (organisation_id, role_spec_id, role_version, status, specification, schema_version,
          specification_hash, supersedes_id, created_by_actor_type, created_by_actor_id, effective_from)
       values ($1, $2, $3, 'ACTIVE', $4::jsonb, $5, $6, $7, $8, $9, now())
       returning id`,
      [
        input.organisationId,
        roleSpecId,
        targetVersion,
        JSON.stringify(specification),
        SCHEMA_VERSION,
        specificationHash,
        previousRoleVersionId,
        input.publishedBy.actorType,
        input.publishedBy.actorId,
      ],
    );
    roleVersionId = created.rows[0].id;
    versionAction = "created";
  }

  const roleVersion = targetVersion;

  // Resolve the binding actor. A brand-new AGENT gets its instance here,
  // because agents.instances.role_version_id is NOT NULL and the version must
  // exist first.
  let actorId = input.binding.actorId;
  if (input.binding.actorType === "AGENT" && actorId === undefined) {
    const displayName = input.binding.agentDisplayName;
    if (!displayName) {
      throw new Error(`binding an AGENT for "${input.roleKey}" requires actorId or agentDisplayName`);
    }
    const existing = await client.query(
      `select id from agents.instances
       where organisation_id = $1 and display_name = $2 order by created_at limit 1`,
      [input.organisationId, displayName],
    );
    if ((existing.rowCount ?? 0) > 0) {
      actorId = existing.rows[0].id;
    } else {
      const createdAgent = await client.query(
        `insert into agents.instances
           (organisation_id, role_version_id, display_name, employment_type, status,
            autonomy_level, runtime_profile_key)
         values ($1, $2, $3, 'PERMANENT', 'AVAILABLE', 'GUIDED', 'hermes-generic')
         returning id`,
        [input.organisationId, roleVersionId, displayName],
      );
      actorId = createdAgent.rows[0].id;
    }
  }
  if (actorId === undefined) {
    throw new Error(`binding for "${input.roleKey}" resolved no actor id`);
  }

  // Re-point the actor's authority binding at the published version.
  const activeAssignment = await client.query(
    `select id, role_version_id from mycelium.actor_role_assignments
     where organisation_id = $1 and actor_type = $2 and actor_id = $3 and status = 'ACTIVE'`,
    [input.organisationId, input.binding.actorType, actorId],
  );

  let assignmentAction: "created" | "repointed" | "unchanged";
  let revokedAssignmentId: string | null = null;

  if (activeAssignment.rowCount === 0) {
    await client.query(
      `insert into mycelium.actor_role_assignments
         (organisation_id, actor_type, actor_id, role_version_id, status, effective_from,
          assigned_by_actor_type, assigned_by_actor_id)
       values ($1, $2, $3, $4, 'ACTIVE', now(), $5, $6)`,
      [
        input.organisationId,
        input.binding.actorType,
        actorId,
        roleVersionId,
        input.publishedBy.actorType,
        input.publishedBy.actorId,
      ],
    );
    assignmentAction = "created";
  } else if (activeAssignment.rows[0].role_version_id === roleVersionId) {
    assignmentAction = "unchanged";
  } else {
    revokedAssignmentId = activeAssignment.rows[0].id;
    // History is preserved: the superseded binding stays, REVOKEd and dated.
    await client.query(
      `update mycelium.actor_role_assignments
       set status = 'REVOKED', revoked_at = now(), revoked_by_actor_type = $2,
           revoked_by_actor_id = $3, revocation_reason = $4
       where id = $1`,
      [
        revokedAssignmentId,
        input.publishedBy.actorType,
        input.publishedBy.actorId,
        `superseded by ${input.roleKey} v${roleVersion} (${specificationHash.slice(0, 12)})`,
      ],
    );
    await client.query(
      `insert into mycelium.actor_role_assignments
         (organisation_id, actor_type, actor_id, role_version_id, status, effective_from,
          assigned_by_actor_type, assigned_by_actor_id)
       values ($1, $2, $3, $4, 'ACTIVE', now(), $5, $6)`,
      [
        input.organisationId,
        input.binding.actorType,
        actorId,
        roleVersionId,
        input.publishedBy.actorType,
        input.publishedBy.actorId,
      ],
    );
    assignmentAction = "repointed";
  }

  // Keep the agent instance's own reference coherent with its binding.
  if (input.binding.actorType === "AGENT") {
    await client.query(
      `update agents.instances set role_version_id = $2, updated_at = now()
       where id = $1 and role_version_id <> $2`,
      [actorId, roleVersionId],
    );
  }

  return {
    roleKey: input.roleKey,
    roleSpecId,
    roleVersionId,
    roleVersion,
    actorId,
    specificationHash,
    versionAction,
    assignmentAction,
    previousRoleVersionId,
    revokedAssignmentId,
  };
}
