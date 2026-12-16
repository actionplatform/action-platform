import { myTeamsOf } from "./orgs";
import { cache } from "react";
import { isAdmin, teamsToCreateIn } from "./permissions";
import { type TeamRow, v1 } from "./v1";

export type Team = { id: string; organizationId: string; name: string; slug: string; description: string | null; oncall: string | null; supportName: string | null; supportUrl: string | null; members: number; projects: number };
export type TeamMember = { id: string; userId: string; name: string; email: string | null; role: string; roleLabel: string };
export type TeamProject = { id: string; name: string };

const teamRows = cache(() => v1.teams());

function team(row: TeamRow, orgId: string): Team {
  return { id: row.id, organizationId: orgId, name: row.name, slug: row.slug, description: row.description ?? null, oncall: row.oncall ?? null, supportName: row.support_name ?? null, supportUrl: row.support_url ?? null, members: row.members.length, projects: row.projects.length };
}

export async function teamsOf(orgId: string): Promise<Team[]> {
  return (await teamRows()).map((r) => team(r, orgId));
}

export async function teamById(orgId: string, id: string): Promise<Team | null> {
  const row = (await teamRows()).find((t) => t.id === id);
  return row ? team(row, orgId) : null;
}

export async function teamMembersOf(teamId: string): Promise<TeamMember[]> {
  const row = (await teamRows()).find((t) => t.id === teamId);
  return (row?.members ?? []).map((m) => ({ id: m.userId, userId: m.userId, name: m.name, email: m.email ?? null, role: m.role, roleLabel: m.role_label }));
}

export async function projectsOfTeam(_orgId: string, teamId: string): Promise<TeamProject[]> {
  const row = (await teamRows()).find((t) => t.id === teamId);
  return row?.projects ?? [];
}

export async function ownableTeams(orgId: string, orgRole: string | null): Promise<{ teams: Team[]; anyTeam: boolean }> {
  const [teams, mine] = await Promise.all([teamsOf(orgId), myTeamsOf()]);
  return { teams: teamsToCreateIn(orgRole, teams, mine), anyTeam: isAdmin(orgRole) };
}
