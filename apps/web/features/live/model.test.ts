import { describe, expect, it } from "vitest";
import type { LiveMachineRow, LiveRoutineRow } from "@/lib/v1";
import { AUDIENCES, DETAILS, elapsedSeconds, filterTasks, initialState, liveReducer, machineActivity, pickStatus, pickTask, routineBadge, sourceLine, stageLabel, stepStates, summarySentence, taskCounts, type LiveAction, type LiveState, type TaskRow } from "./model";

const task = (key: string, over: Partial<TaskRow> = {}): TaskRow => ({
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
});

const machine = (over: Partial<LiveMachineRow> = {}): LiveMachineRow => ({ id: "m1", name: "acme-laptop", os: "macOS 15", studio_version: "1.150.0", online: true, last_seen_at: "2026-12-16T10:00:00Z", running_tasks: 1, active_routines: 1, ...over });

const routine = (over: Partial<LiveRoutineRow> = {}): LiveRoutineRow => ({
  key: "r1",
  routine_id: "R-1",
  name: "Nightly audit",
  schedule_label: "Every day 02:00",
  cron: "0 2 * * *",
  state: "active",
  autonomy: "safe",
  app_names: ["storefront"],
  skill_names: [],
  next_run_at: null,
  last_run_at: null,
  machine: { id: "m1", name: "acme-laptop" },
  online: true,
  project: { id: "p1", name: "acme/storefront" },
  ...over,
});

function run(state: LiveState, ...actions: LiveAction[]): LiveState {
  return actions.reduce(liveReducer, state);
}

const event = (name: string, data: Record<string, unknown>, id: number | null = null): LiveAction => ({ type: "event", event: { id, name, data } });
const base = () => initialState({ tasks: [task("a")], routines: [routine()], machines: [machine()] });

describe("liveReducer", () => {
  it("asks for a task it does not know when it is created, then puts it on top", () => {
    const created = run(base(), event("task.created", { task_key: "b", title: "New", at: "2026-12-16T10:01:00Z" }, 1));
    expect(created.pending).toEqual(["b"]);

    const loaded = run(created, { type: "task", task: task("b") });
    expect(loaded.pending).toEqual([]);
    expect(loaded.tasks.map((t) => t.key)).toEqual(["b", "a"]);
  });

  it("ignores a created event for a task it already has", () => {
    const next = run(base(), event("task.created", { task_key: "a" }, 1));
    expect(next.pending).toEqual([]);
    expect(next.tasks).toHaveLength(1);
  });

  it("moves a task to the stage of a stage event", () => {
    const next = run(base(), event("task.stage", { task_key: "a", stage: "implement", status: "started", at: "2026-12-16T10:02:00Z" }, 2));
    expect(next.tasks[0].stage).toBe("implement");
  });

  it("records the stage in the stages the detail already has", () => {
    const state = initialState({ tasks: [task("a", { stages: [{ stage: "decide", status: "started", at: "2026-12-16T10:00:00Z" }] })], routines: [], machines: [] });
    const next = run(state, event("task.stage", { task_key: "a", stage: "decide", status: "done", at: "2026-12-16T10:01:00Z" }, 3));
    expect(next.tasks[0].stages?.map((s) => s.status)).toEqual(["started", "done"]);
  });

  it("keeps the highest log line for the task", () => {
    const next = run(base(), event("task.log", { task_key: "a", from: 1, to: 5 }, 1), event("task.log", { task_key: "a", from: 6, to: 9 }, 2), event("task.log", { task_key: "a", from: 1, to: 3 }, 3));
    expect(next.logHead).toEqual({ a: 9 });
  });

  it("sets the links of a task", () => {
    const next = run(base(), event("task.links", { task_key: "a", issue_url: "https://example.com/acme/storefront/issues/1", pull_request_url: null }, 1));
    expect(next.tasks[0].links).toEqual({ issue_url: "https://example.com/acme/storefront/issues/1", pull_request_url: null });
  });

  it("finishes a task with its outcome and stop time", () => {
    const next = run(base(), event("task.finished", { task_key: "a", outcome: "failed", at: "2026-12-16T10:05:00Z" }, 1));
    expect(next.tasks[0]).toMatchObject({ status: "failed", finished_at: "2026-12-16T10:05:00Z" });
    expect(elapsedSeconds(next.tasks[0], Date.parse("2026-12-16T12:00:00Z"))).toBe(300);
  });

  it("asks for a task that a stage event names but the list lacks", () => {
    const next = run(base(), event("task.stage", { task_key: "z", stage: "issue", status: "started" }, 1));
    expect(next.pending).toEqual(["z"]);
    expect(run(next, { type: "gone", key: "z" }).pending).toEqual([]);
  });

  it("skips an event it has already applied", () => {
    const first = run(base(), event("task.finished", { task_key: "a", outcome: "done", at: "2026-12-16T10:05:00Z" }, 7));
    const again = run({ ...first, tasks: [task("a")] }, event("task.finished", { task_key: "a", outcome: "failed" }, 7), event("task.finished", { task_key: "a", outcome: "failed" }, 6));
    expect(again.tasks[0].status).toBe("running");
    expect(again.cursor).toBe(7);
  });

  it("flips a machine and its routines when it goes offline and comes back", () => {
    const off = run(base(), event("machine.offline", { machine_id: "m1", last_seen_at: "2026-12-16T09:00:00Z" }, 1));
    expect(off.machines[0]).toMatchObject({ online: false, last_seen_at: "2026-12-16T09:00:00Z" });
    expect(off.routines[0].online).toBe(false);

    const on = run(off, event("machine.online", { machine_id: "m1", at: "2026-12-16T11:00:00Z" }, 2));
    expect(on.machines[0].online).toBe(true);
    expect(on.routines[0].online).toBe(true);
  });

  it("marks the snapshot stale for a machine it does not know", () => {
    expect(run(base(), event("machine.online", { machine_id: "m9" }, 1)).stale).toBe(true);
  });

  it("patches a routine on upsert and counts its runs", () => {
    const upserted = run(base(), event("routine.upsert", { routine_key: "r1", name: "Weekly audit", state: "paused", next_run_at: null }, 1));
    expect(upserted.routines[0]).toMatchObject({ name: "Weekly audit", state: "paused" });

    const ran = run(upserted, event("routine.run", { routine_key: "r1", run_id: "x", status: "started", at: "2026-12-16T10:10:00Z" }, 2));
    expect(ran.runs).toEqual({ r1: 1 });
    expect(ran.routines[0].last_run_at).toBe("2026-12-16T10:10:00Z");
  });

  it("empties a project that stops sharing", () => {
    const state = initialState({ tasks: [task("a"), task("b", { project: { id: "p2", name: "acme/api" } })], routines: [routine()], machines: [] });
    const next = run(state, event("settings.changed", { project_id: "p1", enabled: false }, 1));
    expect(next.tasks.map((t) => t.key)).toEqual(["b"]);
    expect(next.routines).toEqual([]);
  });

  it("reloads when a project starts sharing", () => {
    expect(run(base(), event("settings.changed", { project_id: "p1", enabled: true }, 1)).stale).toBe(true);
  });

  it("replaces the snapshot on load and keeps the stages it had", () => {
    const state = initialState({ tasks: [task("a", { stages: [{ stage: "decide", status: "done", at: "2026-12-16T10:00:00Z" }] })], routines: [], machines: [] });
    const loaded = run({ ...state, stale: true, pending: ["q"] }, { type: "load", snapshot: { tasks: [task("a"), task("c")], routines: [], machines: [machine()] } });
    expect(loaded.tasks.map((t) => t.key)).toEqual(["a", "c"]);
    expect(loaded.tasks[0].stages).toHaveLength(1);
    expect(loaded).toMatchObject({ stale: false, pending: [] });
  });

  it("forgets the cursor on reset so the next stream starts over", () => {
    const next = run(base(), event("task.log", { task_key: "a", to: 1 }, 40), { type: "reset" });
    expect(next).toMatchObject({ cursor: 0, stale: true });
    expect(run(next, event("task.log", { task_key: "a", to: 3 }, 2)).logHead.a).toBe(3);
  });
});

describe("task helpers", () => {
  it("counts and filters by status", () => {
    const tasks = [task("a"), task("b", { status: "done" }), task("c", { status: "failed" }), task("d", { status: "cancelled" })];
    expect(taskCounts(tasks)).toEqual({ all: 4, running: 1, done: 1, failed: 1 });
    expect(filterTasks(tasks, "failed").map((t) => t.key)).toEqual(["c"]);
    expect(filterTasks(tasks, "all")).toHaveLength(4);
  });

  it("falls back to all for an unknown filter and to the first task for an unknown key", () => {
    expect(pickStatus("nope")).toBe("all");
    expect(pickStatus("failed")).toBe("failed");
    expect(pickTask([task("a"), task("b")], "zzz")?.key).toBe("a");
    expect(pickTask([task("a"), task("b")], "b")?.key).toBe("b");
    expect(pickTask([], "b")).toBeNull();
  });

  it("names the stage a task is in", () => {
    expect(stageLabel(task("a", { stage: "pull_request" }))).toBe("Pull request");
    expect(stageLabel(task("a", { stage: null }))).toBe("Starting");
    expect(stageLabel(task("a", { status: "done" }))).toBe("Finished");
  });

  it("builds the five steps from the stage alone", () => {
    expect(stepStates(task("a", { stage: "implement" })).map((s) => s.state)).toEqual(["done", "current", "pending", "pending", "pending"]);
    expect(stepStates(task("a", { stage: "issue", status: "failed" })).map((s) => s.state)).toEqual(["done", "done", "failed", "pending", "pending"]);
    expect(stepStates(task("a", { stage: "review", status: "done" })).every((s) => s.state === "done")).toBe(true);
  });

  it("builds the steps from the recorded stages", () => {
    const stages = [
      { stage: "decide", status: "started", at: "x" },
      { stage: "decide", status: "done", at: "x" },
      { stage: "implement", status: "started", at: "x" },
      { stage: "implement", status: "failed", at: "x" },
    ];
    expect(stepStates(task("a", { stage: "implement", stages })).map((s) => s.state)).toEqual(["done", "failed", "pending", "pending", "pending"]);
  });

  it("counts elapsed time from the start while running", () => {
    expect(elapsedSeconds(task("a"), Date.parse("2026-12-16T10:04:12Z"))).toBe(252);
  });

  it("names the source of a task", () => {
    const routines = [routine()];
    expect(sourceLine(task("a"), routines)).toBe("Manual task");
    expect(sourceLine(task("a", { source: { kind: "routine", routine_key: "r1" } }), routines)).toBe("Routine Nightly audit");
  });
});

describe("routines and machines", () => {
  it("badges a routine by its state and by a running task", () => {
    const running = [task("a", { source: { kind: "routine", routine_key: "r1" } })];
    expect(routineBadge(routine(), running).label).toBe("Running");
    expect(routineBadge(routine(), []).label).toBe("Idle");
    expect(routineBadge(routine({ state: "paused" }), running).label).toBe("Paused");
    expect(routineBadge(routine({ state: "archived" }), []).label).toBe("Archived");
  });

  it("describes what a machine does", () => {
    expect(machineActivity(machine({ running_tasks: 2, active_routines: 2 }))).toBe("2 tasks running, 2 routines active");
    expect(machineActivity(machine({ running_tasks: 1, active_routines: 1 }))).toBe("1 task running, 1 routine active");
    expect(machineActivity(machine({ online: false }))).toBe("Routines wait until Studio opens");
  });
});

describe("summarySentence", () => {
  const who = ["only the person running it", "members of the team that owns the project", "everyone assigned to the project", "every member of the organization"];
  const gets = ["status only", "status and log lines"];

  it.each(AUDIENCES.flatMap((a, i) => DETAILS.map((d, j) => ({ audience: a.id, detail: d.id, text: `Seen by ${who[i]}, plus organization owners and admins. They get ${gets[j]}.` }))))("$audience with $detail", ({ audience, detail, text }) => {
    expect(summarySentence({ enabled: true, audience, detail })).toBe(text);
  });

  it("says nobody sees a project that does not share", () => {
    expect(summarySentence({ enabled: false, audience: "team", detail: "logs" })).toBe("Nobody sees this project on the web.");
  });
});
