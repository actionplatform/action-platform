import { client, type Schemas, unwrap } from "@/lib/api";

export type LiveTaskQuery = { project_id?: string; status?: "running" | "done" | "failed" | "cancelled"; limit?: number; cursor?: string };

export const live = {
  liveTasks: async (query: LiveTaskQuery = {}) => unwrap(await client.GET("/api/v1/live/tasks", { params: { query } })),
  liveTask: async (key: string) => unwrap(await client.GET("/api/v1/live/tasks/{key}", { params: { path: { key } } })),
  liveTaskLogs: async (key: string, after = 0, limit = 500) => unwrap(await client.GET("/api/v1/live/tasks/{key}/logs", { params: { path: { key }, query: { after, limit } } })),
  liveRoutines: async (projectId?: string) => unwrap(await client.GET("/api/v1/live/routines", { params: { query: { project_id: projectId } } })),
  liveRoutineRuns: async (key: string, limit = 20) => unwrap(await client.GET("/api/v1/live/routines/{key}/runs", { params: { path: { key }, query: { limit } } })),
  liveMachines: async () => unwrap(await client.GET("/api/v1/live/machines")),
  liveStatus: async () => unwrap(await client.GET("/api/v1/live/status")),
  liveSettings: async (projectId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}/live/settings", { params: { path: { project_id: projectId } } })),
  saveLiveSettings: async (projectId: string, body: Schemas["LiveSettings"]) => unwrap(await client.PUT("/api/v1/projects/{project_id}/live/settings", { params: { path: { project_id: projectId } }, body })),
};
