import { client, type Schemas, unwrap } from "@/lib/api";

export type AgentSession = Schemas["SessionView"];
export type AgentSessions = Schemas["Sessions"];
export type AgentEvent = Schemas["EventView"];
export type AgentEvents = Schemas["Events"];

export const agents = {
  agentSessions: async (projectId: string, appId: string): Promise<AgentSessions> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions", { params: { path: { project_id: projectId, app_id: appId }, query: { limit: 100 } } })),

  agentSession: async (projectId: string, appId: string, sessionId: string): Promise<AgentSession> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}", { params: { path: { project_id: projectId, app_id: appId, session_id: sessionId } } })),

  agentSessionEvents: async (projectId: string, appId: string, sessionId: string): Promise<AgentEvents> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}/events", { params: { path: { project_id: projectId, app_id: appId, session_id: sessionId } } })),
};
