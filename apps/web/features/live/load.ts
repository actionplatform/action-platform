import { v1, type LiveSettingsRow, type LiveStatusRow } from "@/lib/v1";
import type { Snapshot, TaskRow } from "./model";

const PAGE = 100;
export const MAX_TASK_PAGES = 5;

export async function loadTasks(projectId: string | null): Promise<TaskRow[]> {
  const tasks: TaskRow[] = [];
  let cursor: string | undefined;

  for (let read = 0; read < MAX_TASK_PAGES; read++) {
    const page = await v1.liveTasks({ project_id: projectId ?? undefined, limit: PAGE, cursor });

    tasks.push(...page.items);

    if (!page.next_cursor) break;

    cursor = page.next_cursor;
  }

  return tasks;
}

export async function loadSnapshot(projectId: string | null): Promise<Snapshot> {
  const [tasks, routines, machines] = await Promise.all([
    loadTasks(projectId),
    v1.liveRoutines(projectId ?? undefined),
    v1.liveMachines(),
  ]);

  return { tasks, routines: routines.items, machines: machines.items };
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

export async function runningCount(): Promise<number> {
  try {
    return (await v1.liveTasks({ status: "running", limit: PAGE })).items.length;
  } catch {
    return 0;
  }
}
