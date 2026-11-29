import { client, type Schemas, unwrap } from "@/lib/api";

const path = (projectId: string, appId: string) => ({ project_id: projectId, app_id: appId });
const run = (projectId: string, appId: string, jobId: string) => ({ ...path(projectId, appId), job_id: jobId });

export const aiFix = {
  startAiFix: async (projectId: string, appId: string, body: Schemas["AiFixRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/ai-fix", { params: { path: path(projectId, appId) }, body })),
  aiFixRun: async (projectId: string, appId: string, jobId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}", { params: { path: run(projectId, appId, jobId) } })),
  aiFixTranscript: async (projectId: string, appId: string, jobId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}/transcript", { params: { path: run(projectId, appId, jobId) } })),
  cancelAiFix: async (projectId: string, appId: string, jobId: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}/cancel", { params: { path: run(projectId, appId, jobId) } })),
};
