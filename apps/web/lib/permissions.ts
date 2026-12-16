export const ROLES = ["owner", "admin", "member"] as const;
export type Role = (typeof ROLES)[number];

export const TEAM_ROLES = ["maintainer", "deployer", "developer", "viewer"] as const;
export type TeamRole = (typeof TEAM_ROLES)[number];

export const PERMISSIONS = ["org.manage", "connect.manage", "settings.manage", "team.manage", "project.manage", "app.release", "app.configure", "app.flow", "app.sync", "secrets.view", "secrets.write", "secrets.delete", "secrets.token", "secrets.audit", "hub.read", "hub.publish", "hub.admin"] as const;
export type Permission = (typeof PERMISSIONS)[number];

export const SCOPES = ["read", "write", "release", "admin"] as const;
export type Scope = (typeof SCOPES)[number];

export type Grants = Partial<Record<Permission, boolean>>;

export function isTeamRole(value: string): value is TeamRole {
  return (TEAM_ROLES as readonly string[]).includes(value);
}

export function isAdmin(role: string | null | undefined): boolean {
  return role === "owner" || role === "admin";
}

export type TeamSeat = { id: string; name: string; role: string };

export function managesTeam(orgRole: string | null | undefined, teamId: string, seats: TeamSeat[]): boolean {
  return isAdmin(orgRole) || seats.some((s) => s.id === teamId && s.role === "maintainer");
}

export function teamsToCreateIn<T extends { id: string }>(orgRole: string | null | undefined, teams: T[], seats: TeamSeat[]): T[] {
  if (isAdmin(orgRole)) return teams;
  const maintained = new Set(seats.filter((s) => s.role === "maintainer").map((s) => s.id));
  return teams.filter((t) => maintained.has(t.id));
}

export function isScope(value: string): value is Scope {
  return (SCOPES as readonly string[]).includes(value);
}

export function parseScopes(value: string | null | undefined): Scope[] {
  const seen = new Set<Scope>();
  for (const part of (value ?? "").split(/[\s,]+/)) if (isScope(part)) seen.add(part);
  return SCOPES.filter((s) => seen.has(s));
}

export type RoleInfo = { id: string; label: string; description: string; permissions: string[]; grantable_scopes: string[] };
export type ScopeInfo = { id: string; label: string; description: string; permissions: string[] };
export type PermissionInfo = { id: string; domain?: string; title?: string; description: string; risk?: string };
export type DomainInfo = { id: string; label: string };
export type AccessCatalog = { roles: RoleInfo[]; team_roles: RoleInfo[]; domains?: DomainInfo[]; permissions: PermissionInfo[]; scopes: ScopeInfo[]; default_scopes: string[] };
