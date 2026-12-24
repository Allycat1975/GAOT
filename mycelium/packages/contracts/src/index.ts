import { z } from "zod";

/**
 * Public API contracts and shared Zod schemas.
 *
 * These are the wire-level DTOs exposed by the API and consumed by the web
 * application. They are derived from the domain model but are not the domain
 * model itself.
 */

// ---------------------------------------------------------------------------
// Org chart (Build Bible §101)
// ---------------------------------------------------------------------------

export const VisibleAgentStatusSchema = z.enum([
  "Starting",
  "Working",
  "Needs You",
  "Problem",
]);

export type VisibleAgentStatus = z.infer<typeof VisibleAgentStatusSchema>;

export const OrgChartNodeSchema = z.object({
  id: z.string(),
  type: z.enum(["HUMAN", "AGENT", "DEPARTMENT"]),
  label: z.string(),
  role: z.string().optional(),
  status: VisibleAgentStatusSchema.optional(),
  currentProject: z
    .object({ id: z.string(), name: z.string() })
    .optional(),
  requiresAttention: z.boolean(),
});

export type OrgChartNode = z.infer<typeof OrgChartNodeSchema>;

export const OrgChartEdgeSchema = z.object({
  id: z.string(),
  source: z.string(),
  target: z.string(),
});

export type OrgChartEdge = z.infer<typeof OrgChartEdgeSchema>;

export const OrgChartResponseSchema = z.object({
  nodes: z.array(OrgChartNodeSchema),
  edges: z.array(OrgChartEdgeSchema),
});

export type OrgChartResponse = z.infer<typeof OrgChartResponseSchema>;

// ---------------------------------------------------------------------------
// Human-facing status mapping (Build Bible §102)
// ---------------------------------------------------------------------------

export const INTERNAL_TO_VISIBLE_STATUS: Record<string, VisibleAgentStatus> = {
  QUEUED: "Starting",
  RUNNING: "Working",
  WAITING_TOOL: "Working",
  WAITING_APPROVAL: "Needs You",
  FAILED: "Problem",
};

export function toVisibleStatus(internal: string): VisibleAgentStatus {
  return INTERNAL_TO_VISIBLE_STATUS[internal] ?? "Working";
}

// ---------------------------------------------------------------------------
// Capability schemas (Build Bible §105)
// ---------------------------------------------------------------------------

export const SendEmailSchema = z.object({
  to: z.array(z.string().email()).min(1),
  subject: z.string().min(1).max(998),
  bodyArtifactId: z.string().uuid(),
});

export type SendEmailInput = z.infer<typeof SendEmailSchema>;

export const WebSearchSchema = z.object({
  query: z.string().min(1).max(500),
  maxResults: z.number().int().min(1).max(20).optional(),
});

export type WebSearchInput = z.infer<typeof WebSearchSchema>;

export const MemorySearchSchema = z.object({
  query: z.string().min(1),
  limit: z.number().int().min(1).max(100).optional(),
});

export type MemorySearchInput = z.infer<typeof MemorySearchSchema>;
