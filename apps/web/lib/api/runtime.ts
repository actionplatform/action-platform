import { client, type Schemas, unwrap } from "@/lib/api";

const path = (projectId: string, appId: string) => ({ project_id: projectId, app_id: appId });

export const runtime = {
  runtime: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/runtime", { params: { path: path(projectId, appId) } })),
  changeRuntime: async (projectId: string, appId: string, body: Schemas["RuntimeChange"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/runtime", { params: { path: path(projectId, appId) }, body })),
};
