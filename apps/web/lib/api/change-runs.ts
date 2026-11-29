import { client, type Schemas, unwrap } from "@/lib/api";

const path = (projectId: string, appId: string) => ({ project_id: projectId, app_id: appId });

export const changeRuns = {
  startChangeRun: async (projectId: string, appId: string, body: Schemas["ChangeRunRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/change-runs", { params: { path: path(projectId, appId) }, body })),
  changeRuns: async (projectId: string, appId: string, limit = 5) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/change-runs", { params: { path: path(projectId, appId), query: { limit } } })),
  changeRun: async (projectId: string, appId: string, runId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/change-runs/{run_id}", { params: { path: { ...path(projectId, appId), run_id: runId } } })),
  mergeChangeRun: async (projectId: string, appId: string, runId: string, dryRun: boolean) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/change-runs/{run_id}/merge", { params: { path: { ...path(projectId, appId), run_id: runId } }, body: { dry_run: dryRun } })),
  changeFlow: async () => unwrap(await client.GET("/api/v1/settings/change-flow")),
  setChangeFlow: async (mode: Schemas["ChangeFlowSetting"]["mode"]) => unwrap(await client.PUT("/api/v1/settings/change-flow", { body: { mode } })),
};
