import { client, type Schemas, unwrap } from "@/lib/api";
import type { Filter, RiskInput } from "./types";

const root = (projectId: string) => ({ project_id: projectId });

export const security = {
  report: async (projectId: string, filter: Filter, page: number, perPage: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/security", { params: { path: root(projectId), query: { filter, page, per_page: perPage } } })),
  apps: async (projectId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}/security/apps", { params: { path: root(projectId) } })),
  trend: async (projectId: string, weeks = 5) => unwrap(await client.GET("/api/v1/projects/{project_id}/security/trend", { params: { path: root(projectId), query: { weeks } } })),
  scanState: async (projectId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}/security/scan", { params: { path: root(projectId) } })),
  scan: async (projectId: string) => unwrap(await client.POST("/api/v1/projects/{project_id}/security/scan", { params: { path: root(projectId) } })),
  prompt: async (projectId: string, filter: Filter, vuln?: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/security/prompt", { params: { path: root(projectId), query: { filter, vuln } }, headers: { Accept: "application/json" } })) as Schemas["FixPromptView"],
  openFix: async (projectId: string, appId: string) => unwrap(await client.POST("/api/v1/projects/{project_id}/security/fix-pr", { params: { path: root(projectId) }, body: { app_id: appId } })),
  job: async (id: string) => unwrap(await client.GET("/api/v1/jobs/{id}", { params: { path: { id } } })),
  accept: async (projectId: string, body: RiskInput) => unwrap(await client.POST("/api/v1/projects/{project_id}/security/risks", { params: { path: root(projectId) }, body })),
};
