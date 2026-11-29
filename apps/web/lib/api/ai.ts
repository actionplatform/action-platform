import { client, unwrap } from "@/lib/api";

export type AiSettingsBody = { enabled: boolean; provider: string; model: string; mode?: "ci" | "sandbox"; monthly_token_limit: number; api_key?: string | null };

export const ai = {
  aiSettings: async () => unwrap(await client.GET("/api/v1/settings/ai")),
  setAiSettings: async (body: AiSettingsBody) => unwrap(await client.PUT("/api/v1/settings/ai", { body })),
  removeAiKey: async () => unwrap(await client.DELETE("/api/v1/settings/ai/key")),
  startAiTask: async (projectId: string, appId: string, task: string, params: Record<string, unknown> = {}) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/ai/{task}", { params: { path: { project_id: projectId, app_id: appId, task } }, body: { params } })),
  aiTaskJob: async (projectId: string, appId: string, jobId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ai/jobs/{job_id}", { params: { path: { project_id: projectId, app_id: appId, job_id: jobId } } })),
};
