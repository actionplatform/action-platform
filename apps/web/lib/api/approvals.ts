import { client, unwrap } from "@/lib/api";

type ApprovalStatusFilter = "pending" | "history" | "approved" | "rejected" | "expired" | "cancelled";

export const approvals = {
  approvals: async (status?: ApprovalStatusFilter, project?: string, kind?: string) =>
    unwrap(await client.GET("/api/v1/approvals", { params: { query: { ...(status ? { status } : {}), ...(project ? { project } : {}), ...(kind ? { kind } : {}) } } })),
  approvalCounts: async () => unwrap(await client.GET("/api/v1/approvals/counts")),
  approval: async (id: string) => unwrap(await client.GET("/api/v1/approvals/{request_id}", { params: { path: { request_id: id } } })),
  approve: async (id: string, note: string | null) =>
    unwrap(await client.POST("/api/v1/approvals/{request_id}/approve", { params: { path: { request_id: id } }, body: { note } })),
  reject: async (id: string, note: string | null) =>
    unwrap(await client.POST("/api/v1/approvals/{request_id}/reject", { params: { path: { request_id: id } }, body: { note } })),
};
