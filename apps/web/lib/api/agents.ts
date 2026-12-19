import { client, type Schemas, unwrap } from "@/lib/api";

export type AgentSession = Schemas["SessionView"];
export type AgentSessions = Schemas["Sessions"];
export type AgentSessionPage = Schemas["SessionPage"];
export type AgentEvent = Schemas["EventView"];
export type AgentEvents = Schemas["Events"];
export type AgentSettings = Schemas["AgentSettings"];
export type AgentVisibility = AgentSettings["visibility"];

export const agents = {
  agentSettings: async (projectId: string): Promise<AgentSettings> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/agent-sessions/settings", { params: { path: { project_id: projectId } } })),

  saveAgentSettings: async (projectId: string, body: AgentSettings): Promise<AgentSettings> =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/agent-sessions/settings", { params: { path: { project_id: projectId } }, body })),

  agentSessions: async (projectId: string, appId: string): Promise<AgentSessions> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions", { params: { path: { project_id: projectId, app_id: appId }, query: { limit: 100 } } })),

  agentSession: async (projectId: string, appId: string, sessionId: string): Promise<AgentSession> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}", { params: { path: { project_id: projectId, app_id: appId, session_id: sessionId } } })),

  agentSessionEvents: async (projectId: string, appId: string, sessionId: string): Promise<AgentEvents> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}/events", { params: { path: { project_id: projectId, app_id: appId, session_id: sessionId } } })),

  organizationAgentSessions: async (query: { page: number; per: number; q?: string }): Promise<AgentSessionPage> =>
    unwrap(await client.GET("/api/v1/agent-sessions", { params: { query: { page: query.page, per: query.per, q: query.q || undefined } } })),

  organizationAgentSession: async (sessionId: string): Promise<AgentSession> =>
    unwrap(await client.GET("/api/v1/agent-sessions/{session_id}", { params: { path: { session_id: sessionId } } })),

  organizationAgentSessionEvents: async (sessionId: string): Promise<AgentEvents> =>
    unwrap(await client.GET("/api/v1/agent-sessions/{session_id}/events", { params: { path: { session_id: sessionId } } })),
};
