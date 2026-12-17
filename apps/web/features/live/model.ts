import { formatDuration, relativeTime, utc } from "@/lib/time";
import type { LiveAudience, LiveDetail, LiveMachineRow, LiveRoutineRow, LiveSettingsRow, LiveStageRow, LiveStepRow, LiveTaskRow } from "@/lib/v1";

export const STAGES = [
  { id: "decide", label: "Decide" },
  { id: "implement", label: "Implement" },
  { id: "issue", label: "Issue" },
  { id: "pull_request", label: "Pull request" },
  { id: "review", label: "Review" },
] as const;

export type StageId = (typeof STAGES)[number]["id"];
export type StepState = "done" | "current" | "failed" | "pending";

export type TaskRow = LiveTaskRow & { stages?: LiveStageRow[]; steps?: LiveStepRow[] };
export type Snapshot = { tasks: TaskRow[]; routines: LiveRoutineRow[]; machines: LiveMachineRow[] };

export type LiveState = Snapshot & {
  cursor: number;
  pending: string[];
  stale: boolean;
  logHead: Record<string, number>;
  runs: Record<string, number>;
};

export type StreamEvent = { id: number | null; name: string; data: Record<string, unknown> };

export type LiveAction =
  | { type: "load"; snapshot: Snapshot }
  | { type: "task"; task: TaskRow }
  | { type: "gone"; key: string }
  | { type: "event"; event: StreamEvent }
  | { type: "reset" };

export const EVENT_NAMES = ["task.created", "task.stage", "task.log", "task.links", "task.finished", "routine.upsert", "routine.run", "machine.heartbeat", "machine.online", "machine.offline", "settings.changed"] as const;

export function initialState(snapshot: Snapshot): LiveState {
  return { ...snapshot, cursor: 0, pending: [], stale: false, logHead: {}, runs: {} };
}

function text(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

function count(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function withPending(state: LiveState, key: string): LiveState {
  return state.pending.includes(key) ? state : { ...state, pending: [...state.pending, key] };
}

function patchTask(state: LiveState, key: string, patch: (task: TaskRow) => TaskRow): LiveState {
  if (!state.tasks.some((t) => t.key === key)) return withPending(state, key);

  return { ...state, tasks: state.tasks.map((t) => (t.key === key ? patch(t) : t)) };
}

function patchMachine(state: LiveState, id: string, patch: Partial<LiveMachineRow>): LiveState {
  if (!state.machines.some((m) => m.id === id)) return { ...state, stale: true };

  const online = patch.online;

  return {
    ...state,
    machines: state.machines.map((m) => (m.id === id ? { ...m, ...patch } : m)),
    routines: online === undefined ? state.routines : state.routines.map((r) => (r.machine.id === id ? { ...r, online } : r)),
  };
}

function addStage(stages: LiveStageRow[] | undefined, next: LiveStageRow): LiveStageRow[] | undefined {
  if (!stages) return stages;
  if (stages.some((s) => s.stage === next.stage && s.status === next.status)) return stages;

  return [...stages, next];
}

const STEP_EFFECTS = ["read", "local", "externalReversible", "externalIrreversible"];
const STEP_STATUSES = ["pending", "waiting", "running", "done", "failed", "refused"];
const STEP_SETTLED = ["done", "failed", "refused"];

function stepOf(value: unknown, at: string): LiveStepRow | null {
  if (typeof value !== "object" || value === null) return null;

  const raw = value as Record<string, unknown>;
  const stepId = text(raw.step_id);
  const appName = text(raw.app_name);
  const title = text(raw.title);
  const effect = text(raw.effect);
  const status = text(raw.status);

  if (!stepId || !appName || !title || !effect || !status) return null;
  if (!STEP_EFFECTS.includes(effect) || !STEP_STATUSES.includes(status)) return null;

  return { step_id: stepId, app_name: appName, title, tool: text(raw.tool), effect, status, output: null, error: null, at };
}

function upsertStep(steps: LiveStepRow[], next: LiveStepRow): LiveStepRow[] {
  const known = steps.find((s) => s.app_name === next.app_name && s.step_id === next.step_id);

  if (!known) return [...steps, next];

  return steps.map((s) => (s === known ? { ...next, output: known.output, error: known.error } : s));
}

function applyEvent(state: LiveState, event: StreamEvent): LiveState {
  const { name, data } = event;
  const key = text(data.task_key);
  const at = text(data.at) ?? new Date().toISOString();

  switch (name) {
    case "task.created":
      return key && !state.tasks.some((t) => t.key === key) ? withPending(state, key) : state;
    case "task.stage": {
      const stage = text(data.stage);
      const status = text(data.status);
      if (!key || !stage || !status) return state;

      const step = stepOf(data.step, at);
      const next = patchTask(state, key, (t) => ({ ...t, stage, stages: addStage(t.stages, { stage, status, at }), steps: step && t.steps ? upsertStep(t.steps, step) : t.steps }));

      return step && STEP_SETTLED.includes(step.status) ? withPending(next, key) : next;
    }
    case "task.log": {
      const to = count(data.to);
      if (!key || to === null) return state;

      return { ...state, logHead: { ...state.logHead, [key]: Math.max(state.logHead[key] ?? 0, to) } };
    }
    case "task.links":
      return key ? patchTask(state, key, (t) => ({ ...t, links: { issue_url: text(data.issue_url), pull_request_url: text(data.pull_request_url) } })) : state;
    case "task.finished": {
      const outcome = text(data.outcome);
      if (!key || !outcome) return state;

      return patchTask(state, key, (t) => ({ ...t, status: outcome, finished_at: t.finished_at ?? at }));
    }
    case "routine.upsert": {
      const routine = text(data.routine_key);
      if (!routine) return state;
      if (!state.routines.some((r) => r.key === routine)) return { ...state, stale: true };

      return { ...state, routines: state.routines.map((r) => (r.key === routine ? { ...r, name: text(data.name) ?? r.name, state: text(data.state) ?? r.state, next_run_at: text(data.next_run_at) } : r)) };
    }
    case "routine.run": {
      const routine = text(data.routine_key);
      if (!routine) return state;

      return { ...state, runs: { ...state.runs, [routine]: (state.runs[routine] ?? 0) + 1 }, routines: state.routines.map((r) => (r.key === routine ? { ...r, last_run_at: at } : r)) };
    }
    case "machine.online": {
      const id = text(data.machine_id);

      return id ? patchMachine(state, id, { online: true, last_seen_at: at }) : state;
    }
    case "machine.offline": {
      const id = text(data.machine_id);

      return id ? patchMachine(state, id, { online: false, last_seen_at: text(data.last_seen_at) ?? at }) : state;
    }
    case "machine.heartbeat": {
      const id = text(data.machine_id);
      if (!id) return state;

      return patchMachine(state, id, { online: true, last_seen_at: at, running_tasks: count(data.running_tasks) ?? 0, active_routines: count(data.active_routines) ?? 0 });
    }
    case "settings.changed": {
      const project = text(data.project_id);
      if (!project || data.enabled !== false) return { ...state, stale: true };

      return { ...state, stale: true, tasks: state.tasks.filter((t) => t.project.id !== project), routines: state.routines.filter((r) => r.project.id !== project) };
    }
    default:
      return state;
  }
}

export function liveReducer(state: LiveState, action: LiveAction): LiveState {
  switch (action.type) {
    case "load": {
      const known = new Map(state.tasks.map((t) => [t.key, t]));
      const tasks = action.snapshot.tasks.map((t) => (t.stages ? t : { ...t, stages: known.get(t.key)?.stages, steps: known.get(t.key)?.steps }));

      return { ...state, ...action.snapshot, tasks, stale: false, pending: [] };
    }
    case "task": {
      const pending = state.pending.filter((k) => k !== action.task.key);
      const exists = state.tasks.some((t) => t.key === action.task.key);
      const tasks = exists ? state.tasks.map((t) => (t.key === action.task.key ? action.task : t)) : [action.task, ...state.tasks];

      return { ...state, tasks, pending };
    }
    case "gone":
      return { ...state, pending: state.pending.filter((k) => k !== action.key) };
    case "reset":
      return { ...state, cursor: 0, stale: true };
    case "event": {
      const { id } = action.event;
      if (id !== null && id <= state.cursor) return state;

      return applyEvent(id === null ? state : { ...state, cursor: id }, action.event);
    }
  }
}

export function elapsedSeconds(task: Pick<TaskRow, "started_at" | "finished_at">, now: number): number {
  const end = task.finished_at ? utc(task.finished_at).getTime() : now;

  return Math.max(0, Math.floor((end - utc(task.started_at).getTime()) / 1000));
}

export function elapsedLabel(task: Pick<TaskRow, "started_at" | "finished_at">, now: number): string {
  return formatDuration(elapsedSeconds(task, now));
}

export function stageIndex(stage: string | null | undefined): number {
  return STAGES.findIndex((s) => s.id === stage);
}

export function stageLabel(task: Pick<TaskRow, "status" | "stage">): string {
  if (task.status === "done") return "Finished";
  if (task.status === "failed") return "Failed";
  if (task.status === "cancelled") return "Cancelled";

  return STAGES[stageIndex(task.stage)]?.label ?? "Starting";
}

export function stepStates(task: Pick<TaskRow, "status" | "stage" | "stages">): { id: StageId; label: string; state: StepState }[] {
  const reached = task.stages?.length ? Math.max(...task.stages.map((s) => stageIndex(s.stage))) : stageIndex(task.stage);

  return STAGES.map((s, i) => {
    const own = task.stages?.filter((x) => x.stage === s.id).at(-1);
    let state: StepState = "pending";

    if (task.status === "done") state = "done";
    else if (own?.status === "failed") state = "failed";
    else if (own?.status === "done" || i < reached) state = "done";
    else if (own?.status === "started" || i === reached) state = task.status === "failed" ? "failed" : "current";

    return { id: s.id, label: s.label, state };
  });
}

export type StepTone = "neutral" | "info" | "success" | "danger" | "warning";

export const STEP_STATUS: Record<string, { label: string; tone: StepTone }> = {
  pending: { label: "Pending", tone: "neutral" },
  waiting: { label: "Needs approval", tone: "warning" },
  running: { label: "Running", tone: "info" },
  done: { label: "Done", tone: "success" },
  failed: { label: "Failed", tone: "danger" },
  refused: { label: "Refused", tone: "danger" },
};

export const STEP_EFFECT: Record<string, { label: string; tone: StepTone; irreversible: boolean }> = {
  read: { label: "Read", tone: "neutral", irreversible: false },
  local: { label: "Local", tone: "neutral", irreversible: false },
  externalReversible: { label: "External reversible", tone: "warning", irreversible: false },
  externalIrreversible: { label: "External irreversible", tone: "danger", irreversible: true },
};

export function stepApps(steps: Pick<LiveStepRow, "app_name">[]): number {
  return new Set(steps.map((s) => s.app_name)).size;
}

export const STATUS_FILTERS = [
  { id: "all", label: "All" },
  { id: "running", label: "Running" },
  { id: "done", label: "Done" },
  { id: "failed", label: "Failed" },
] as const;

export type StatusFilter = (typeof STATUS_FILTERS)[number]["id"];

export function pickStatus(raw: string | null | undefined): StatusFilter {
  return STATUS_FILTERS.find((f) => f.id === raw)?.id ?? "all";
}

export function filterTasks(tasks: TaskRow[], filter: StatusFilter): TaskRow[] {
  return filter === "all" ? tasks : tasks.filter((t) => t.status === filter);
}

export function taskCounts(tasks: TaskRow[]): Record<StatusFilter, number> {
  return { all: tasks.length, running: filterTasks(tasks, "running").length, done: filterTasks(tasks, "done").length, failed: filterTasks(tasks, "failed").length };
}

export function pickTask(tasks: TaskRow[], key: string | null | undefined): TaskRow | null {
  return tasks.find((t) => t.key === key) ?? tasks[0] ?? null;
}

export const TASK_TONE: Record<string, "info" | "success" | "danger" | "neutral"> = { running: "info", done: "success", failed: "danger", cancelled: "neutral" };
export const TASK_LABEL: Record<string, string> = { running: "Running", done: "Done", failed: "Failed", cancelled: "Cancelled" };
export const TASK_DOT: Record<string, string> = { running: "bg-status-run", done: "bg-status-ok", failed: "bg-status-bad", cancelled: "bg-muted-foreground" };

export function sourceLine(task: Pick<TaskRow, "source">, routines: LiveRoutineRow[]): string {
  if (task.source.kind !== "routine") return "Manual task";

  const name = routines.find((r) => r.key === task.source.routine_key)?.name;

  return name ? `Routine ${name}` : "Routine";
}

export type RoutineBadge = { id: "running" | "idle" | "paused" | "archived"; label: string; tone: "info" | "success" | "neutral" };

export function routineBadge(routine: Pick<LiveRoutineRow, "key" | "state">, tasks: Pick<TaskRow, "status" | "source">[]): RoutineBadge {
  if (routine.state === "archived") return { id: "archived", label: "Archived", tone: "neutral" };
  if (routine.state === "paused") return { id: "paused", label: "Paused", tone: "neutral" };
  if (tasks.some((t) => t.status === "running" && t.source.routine_key === routine.key)) return { id: "running", label: "Running", tone: "info" };

  return { id: "idle", label: "Idle", tone: "success" };
}

export function dayLabel(value: string | null | undefined, now: number): string {
  if (!value) return "Not scheduled";

  const at = utc(value);
  const today = new Date(now);
  const days = Math.round((new Date(at.getFullYear(), at.getMonth(), at.getDate()).getTime() - new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime()) / 86_400_000);
  const time = at.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });
  const day = days === 0 ? "Today" : days === 1 ? "Tomorrow" : days === -1 ? "Yesterday" : at.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });

  return `${day} ${time}`;
}

export function runResult(run: { status: string; task_ids: string[]; reason: string | null }): string {
  if (run.status === "skipped") return run.reason ? `Skipped, ${run.reason}` : "Skipped";
  if (run.status === "started") return "Running";

  const n = run.task_ids.length;

  return n === 0 ? "Finished" : `Finished, ${n} ${n === 1 ? "task" : "tasks"}`;
}

export function machineStatus(machine: Pick<LiveMachineRow, "online" | "last_seen_at">, now: number): string {
  return machine.online ? "Online" : `Offline, seen ${relativeTime(machine.last_seen_at, now)}`;
}

export const AUTONOMY: Record<string, string> = { ask: "Ask", safe: "Safe", full: "Full" };

export function machineActivity(machine: Pick<LiveMachineRow, "online" | "running_tasks" | "active_routines">): string {
  if (!machine.online) return "Routines wait until Studio opens";

  const tasks = `${machine.running_tasks} ${machine.running_tasks === 1 ? "task" : "tasks"} running`;
  const routines = `${machine.active_routines} ${machine.active_routines === 1 ? "routine" : "routines"} active`;

  return `${tasks}, ${routines}`;
}

export const AUDIENCES: { id: LiveAudience; label: string; hint: string }[] = [
  { id: "me", label: "Only me", hint: "Run owner" },
  { id: "team", label: "My team", hint: "Members of the owning team" },
  { id: "project", label: "Project", hint: "Assigned members" },
  { id: "org", label: "Organization", hint: "All members" },
];

export const DETAILS: { id: LiveDetail; label: string; hint: string }[] = [
  { id: "status", label: "Status only", hint: "No log lines" },
  { id: "logs", label: "Full logs", hint: "Redacted and truncated" },
];

export const SHARING_OFF = "Live sharing is disabled for this project.";

export function audienceHint(audience: LiveAudience, teamName: string | null): string {
  if (audience === "team") return teamName ? `Members of ${teamName}` : "No team assigned";

  return AUDIENCES.find((a) => a.id === audience)?.hint ?? "";
}

export function summarySentence(settings: Pick<LiveSettingsRow, "enabled" | "audience" | "detail">, teamName: string | null = null): string {
  if (!settings.enabled) return SHARING_OFF;

  const logs = settings.detail === "logs";
  const gets = logs ? "status and log lines" : "status only";
  let head: string;

  if (settings.audience === "me") head = `Only the person running a task can see its ${gets}.`;
  else if (settings.audience === "org") head = `Every organization member can see ${gets}.`;
  else if (teamName) head = `Members of ${teamName} can see ${gets}.`;
  else head = "No team owns this project, so only organization owners and admins can see it.";

  const viewers = logs ? " Viewers see status only, never log lines." : "";
  const admins = ` Organization owners and admins see every run${logs ? ", with log lines" : ""}.`;

  return `${head}${viewers}${admins}`;
}

export function audienceLabel(audience: LiveAudience): string {
  return AUDIENCES.find((a) => a.id === audience)?.label ?? audience;
}

export function visibilityLine(audience: LiveAudience | null, detail: LiveDetail): string {
  const shown = `Detail: ${detail === "logs" ? "full logs" : "status only"}.`;

  return audience ? `Visible to ${audienceLabel(audience)}. ${shown}` : shown;
}

export const ROLE_ROWS: { role: string; access: string }[] = [
  { role: "Owner, Admin", access: "All sharing projects" },
  { role: "Maintainer", access: "Selected audience" },
  { role: "Deployer", access: "Selected audience" },
  { role: "Developer", access: "Selected audience" },
  { role: "Viewer", access: "Status only" },
];
