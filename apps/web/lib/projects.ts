import { cache } from "react";
import { ApiError } from "./api";
import type { Grants } from "./permissions";
import type { ArchivedFilter } from "./api/projects";
import { type ProjectRow, v1 } from "./v1";

export type Project = { id: string; organizationId: string; name: string; slug: string; description: string | null; teamId: string | null; teamName: string | null; apps: number; appList: { id: string; name: string }[]; updatedAt: string; tearingDown: boolean; archived: boolean; role: string | null; permissions: Partial<Grants> };
export type App = { id: string; projectId: string; registryId: string; name: string; sourceHostId: string | null; lastSyncedAt: Date | null; archived: boolean };

function project(row: ProjectRow, orgId: string): Project {
  return { id: row.id, organizationId: row.organization?.id ?? orgId, name: row.name, slug: row.slug, description: row.description ?? null, teamId: row.team?.id ?? null, teamName: row.team?.name ?? null, apps: row.apps.length, appList: row.apps.map((a) => ({ id: a.id, name: a.name })), updatedAt: row.updated_at ?? row.created_at ?? "", tearingDown: row.tearing_down ?? false, archived: !!row.archived_at, role: row.role ?? null, permissions: row.permissions ?? {} };
}

function app(row: ProjectRow["apps"][number], projectId: string): App {
  return { id: row.id, projectId, registryId: row.registry_id, name: row.name, sourceHostId: row.source_host_id ?? null, lastSyncedAt: row.last_synced_at ? new Date(row.last_synced_at) : null, archived: !!row.archived_at };
}

export async function projectsOf(orgId: string, archived: ArchivedFilter = "exclude"): Promise<Project[]> {
  return (await v1.projects(orgId, archived)).map((r) => project(r, orgId));
}

const projectRow = cache(async (id: string): Promise<ProjectRow | null> => {
  try {
    return await v1.project(id);
  } catch (e) {
    if (e instanceof ApiError && (e.status === 403 || e.status === 404)) return null;
    throw e;
  }
});

export function preloadProject(id: string): void {
  void projectRow(id).catch(() => null);
}

export async function projectById(orgId: string, id: string): Promise<Project | null> {
  const row = await projectRow(id);
  return row ? project(row, orgId) : null;
}

export async function appsOf(projectId: string): Promise<App[]> {
  const row = await projectRow(projectId);
  return row ? row.apps.map((a) => app(a, projectId)) : [];
}

export async function appRowsOf(projectId: string): Promise<ProjectRow["apps"]> {
  return (await projectRow(projectId))?.apps ?? [];
}

export async function appById(projectId: string, id: string): Promise<App | null> {
  return (await appsOf(projectId)).find((a) => a.id === id) ?? null;
}

export async function projectGrants(projectId: string): Promise<Partial<Grants>> {
  return (await projectRow(projectId))?.permissions ?? {};
}
