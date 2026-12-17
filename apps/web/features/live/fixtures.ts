import type { LiveMachineRow, LiveRoutineRow, LiveStepRow } from "@/lib/v1";
import type { Snapshot, TaskRow } from "./model";

export function task(key: string, over: Partial<TaskRow> = {}): TaskRow {
  return {
    key,
    task_id: `T-${key}`,
    title: `Task ${key}`,
    status: "running",
    stage: "decide",
    source: { kind: "manual", routine_key: null },
    machine: { id: "m1", name: "acme-laptop" },
    project: { id: "p1", name: "acme/storefront" },
    app_name: "storefront",
    started_at: "2026-12-16T10:00:00Z",
    finished_at: null,
    elapsed_seconds: 0,
    links: { issue_url: null, pull_request_url: null },
    summary: null,
    detail: "logs",
    ...over,
  };
}

export function step(id: string, over: Partial<LiveStepRow> = {}): LiveStepRow {
  return { step_id: id, app_name: "storefront", title: `Step ${id}`, tool: "shell", effect: "read", status: "running", output: null, error: null, at: "2026-12-16T10:01:00Z", ...over };
}

export function machine(over: Partial<LiveMachineRow> = {}): LiveMachineRow {
  return { id: "m1", name: "acme-laptop", os: "macOS 15", studio_version: "1.150.0", online: true, last_seen_at: "2026-12-16T10:00:00Z", running_tasks: 1, active_routines: 1, ...over };
}

export function routine(over: Partial<LiveRoutineRow> = {}): LiveRoutineRow {
  return {
    key: "r1",
    routine_id: "R-1",
    name: "Nightly audit",
    schedule_label: "Every day 02:00",
    cron: "0 2 * * *",
    state: "active",
    autonomy: "safe",
    app_names: ["storefront"],
    skill_names: ["test-hygiene"],
    next_run_at: null,
    last_run_at: null,
    machine: { id: "m1", name: "acme-laptop" },
    online: true,
    project: { id: "p1", name: "acme/storefront" },
    ...over,
  };
}

export function snapshot(over: Partial<Snapshot> = {}): Snapshot {
  return { tasks: [task("a")], routines: [routine()], machines: [machine()], ...over };
}

export function many<T>(count: number, make: (n: number) => T): T[] {
  return Array.from({ length: count }, (_, i) => make(i + 1));
}
