import { v1, type LiveSettingsRow, type LiveStatusRow, type ProjectRow } from "@/lib/v1";
import type { Snapshot } from "./model";

const PAGE = 100;

export async function loadSnapshot(projectId: string | null): Promise<Snapshot> {
  const [tasks, routines, machines] = await Promise.all([
    v1.liveTasks({ project_id: projectId ?? undefined, limit: PAGE }),
    v1.liveRoutines(projectId ?? undefined),
    v1.liveMachines(),
  ]);

  return { tasks: tasks.items, routines: routines.items, machines: machines.items };
}

export type ProjectOption = { id: string; name: string };

export type LiveScope = { projects: ProjectOption[]; shared: boolean; project: string | null };

export function pickProject(projects: ProjectOption[], raw: string | string[] | undefined): string | null {
  const id = Array.isArray(raw) ? raw[0] : raw;

  return projects.some((p) => p.id === id) ? (id as string) : null;
}

export function scopeOf(status: LiveStatusRow, raw: string | string[] | undefined): LiveScope {
  const projects = status.projects.filter((p) => p.enabled).map(({ id, name }) => ({ id, name }));

  return { projects, shared: projects.length > 0, project: pickProject(projects, raw) };
}

export async function loadLive(rawProject: string | string[] | undefined): Promise<{ scope: LiveScope; snapshot: Snapshot }> {
  const scope = scopeOf(await v1.liveStatus(), rawProject);

  return { scope, snapshot: await loadSnapshot(scope.project) };
}

export async function loadAudiences(snapshot: Snapshot): Promise<Record<string, LiveSettingsRow>> {
  const ids = [...new Set(snapshot.tasks.map((t) => t.project.id))];
  const found = await Promise.allSettled(ids.map((id) => v1.liveSettings(id)));
  const audiences: Record<string, LiveSettingsRow> = {};

  found.forEach((r, i) => {
    if (r.status === "fulfilled") audiences[ids[i]] = r.value;
  });

  return audiences;
}

export type Sharing = { project: ProjectOption; settings: LiveSettingsRow };

export async function loadSharing(projects: ProjectRow[]): Promise<Sharing[]> {
  const managed = projects.filter((p) => !p.archived_at && p.permissions["project.manage"]);
  const found = await Promise.all(managed.map((p) => v1.liveSettings(p.id)));

  return managed.map((p, i) => ({ project: { id: p.id, name: p.name }, settings: found[i] }));
}

export async function runningCount(): Promise<number> {
  try {
    return (await v1.liveTasks({ status: "running", limit: PAGE })).items.length;
  } catch {
    return 0;
  }
}
