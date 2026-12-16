import { client, type Schemas, unwrap } from "@/lib/api";
import type { PageQuery, Paged } from "@/lib/page";

export const organization = {
  dashboard: async (tz?: string) => unwrap(await client.GET("/api/v1/dashboard", { params: { query: tz ? { tz } : {} } })),
  dashboardInProgress: async () => unwrap(await client.GET("/api/v1/dashboard/in-progress")),
  insights: async (query: { scope: "org" | "project"; id?: string; period: number; section: "overview" | "delivery" | "risk"; page?: number; per_page?: number }) =>
    unwrap(await client.GET("/api/v1/insights", { params: { query } })),
  me: async () => unwrap(await client.GET("/api/v1/me")),
  access: async () => unwrap(await client.GET("/api/v1/access")),
  organizations: async () => unwrap(await client.GET("/api/v1/organizations")),
  teams: async () => unwrap(await client.GET("/api/v1/teams")) as Schemas["TeamRow"][],
  createTeam: async (name: string, description = "") => unwrap(await client.POST("/api/v1/teams", { body: { name, description } })),
  updateTeam: async (id: string, name: string, description = "", contacts: { oncall?: string; support_name?: string; support_url?: string } = {}) => unwrap(await client.PUT("/api/v1/teams/{team_id}", { params: { path: { team_id: id } }, body: { name, description, ...contacts } })),
  deleteTeam: async (id: string) => unwrap(await client.DELETE("/api/v1/teams/{team_id}", { params: { path: { team_id: id } } })),
  addTeamMember: async (teamId: string, userId: string, role: string) => unwrap(await client.POST("/api/v1/teams/{team_id}/members", { params: { path: { team_id: teamId } }, body: { user_id: userId, role } })),
  setTeamMemberRole: async (teamId: string, userId: string, role: string) =>
    unwrap(await client.PUT("/api/v1/teams/{team_id}/members/{user_id}", { params: { path: { team_id: teamId, user_id: userId } }, body: { role } })),
  removeTeamMember: async (teamId: string, userId: string) =>
    unwrap(await client.DELETE("/api/v1/teams/{team_id}/members/{user_id}", { params: { path: { team_id: teamId, user_id: userId } } })),
  members: async () => unwrap(await client.GET("/api/v1/members")) as Schemas["MemberRow"][],
  membersPage: async (q: PageQuery) => unwrap(await client.GET("/api/v1/members", { params: { query: q } })) as Paged<Schemas["MemberRow"]>,
  setMemberRole: async (userId: string, role: string) => unwrap(await client.PATCH("/api/v1/members/{user_id}", { params: { path: { user_id: userId } }, body: { role } })),
  removeMember: async (userId: string) => unwrap(await client.DELETE("/api/v1/members/{user_id}", { params: { path: { user_id: userId } } })),
  invitations: async () => unwrap(await client.GET("/api/v1/invitations")) as Schemas["InvitationRow"][],
  invite: async (email: string, role: string, teams: { team_id: string; role: string }[] = []) => unwrap(await client.POST("/api/v1/invitations", { body: { email, role, teams, team_ids: [] } })),
  resendInvitation: async (id: string) => unwrap(await client.POST("/api/v1/invitations/{id}/resend", { params: { path: { id } } })),
  cancelInvitation: async (id: string) => unwrap(await client.DELETE("/api/v1/invitations/{id}", { params: { path: { id } } })),
  auditEvents: async (q: PageQuery) => unwrap(await client.GET("/api/v1/audit-events", { params: { query: q } })) as Paged<Schemas["AuditEventRow"]>,
  updateOrganization: async (body: { name?: string; slug?: string }) => unwrap(await client.PATCH("/api/v1/organization", { body })),
  gitAuthor: async () => unwrap(await client.GET("/api/v1/settings/git-author")),
  setGitAuthor: async (name: string, email: string) => unwrap(await client.PUT("/api/v1/settings/git-author", { body: { name, email } })),
  backMergeMode: async () => unwrap(await client.GET("/api/v1/settings/back-merge")),
  setBackMergeMode: async (mode: Schemas["BackMergeSetting"]["mode"]) => unwrap(await client.PUT("/api/v1/settings/back-merge", { body: { mode } })),
  protectionDefault: async () => unwrap(await client.GET("/api/v1/settings/protection")),
  setProtectionDefault: async (enforce: boolean) => unwrap(await client.PUT("/api/v1/settings/protection", { body: { enforce } })),
  leaveOrganization: async () => unwrap(await client.POST("/api/v1/organization/leave")),
  deleteOrganization: async (id: string, confirm: string, repositories = false, cloud = false) =>
    unwrap(await client.DELETE("/api/v1/organizations/{organization_id}", { params: { path: { organization_id: id }, query: { confirm, repositories, cloud } } })),
};
