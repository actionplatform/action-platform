import { client, type Schemas, unwrap } from "@/lib/api";

const scoped = (project: string | null) => ({ params: { query: project ? { project } : {} } });

export const approvalPolicies = {
  approvalPolicies: async (project: string | null = null) => unwrap(await client.GET("/api/v1/approval-policies", scoped(project))),
  saveApprovalPolicies: async (project: string | null, body: Schemas["ApprovalPoliciesChange"]) => unwrap(await client.PUT("/api/v1/approval-policies", { ...scoped(project), body })),
  dropApprovalPolicies: async (project: string) => unwrap(await client.DELETE("/api/v1/approval-policies", { params: { query: { project } } })),
  approvalPreview: async (project: string | null = null) => unwrap(await client.GET("/api/v1/approval-policies/preview", scoped(project))),
};
