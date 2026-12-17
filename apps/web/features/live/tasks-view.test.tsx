import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { machine, routine, snapshot, task } from "./fixtures";

const actions = vi.hoisted(() => ({ liveSnapshot: vi.fn(), liveTask: vi.fn(), liveTaskLogs: vi.fn() }));

vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/live/tasks",
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

import { TasksView } from "./tasks-view";

const projects = [{ id: "p1", name: "acme/storefront" }];
const scope = { projects, shared: true, project: null };

const tasks = [
  task("a", { title: "Fix flaky checkout test", stage: "implement", source: { kind: "routine", routine_key: "r1" } }),
  task("b", { title: "Remove dead flag", status: "done", stage: "review", finished_at: "2026-12-16T10:06:12Z" }),
  task("c", { title: "Migrate date helpers", status: "failed", stage: "implement", finished_at: "2026-12-16T10:03:00Z", detail: "status" }),
];

function open(search = "", over: Partial<Parameters<typeof TasksView>[0]> = {}) {
  window.history.replaceState(null, "", `/live/tasks${search}`);

  return render(<TasksView snapshot={snapshot({ tasks, routines: [routine()], machines: [machine()] })} scope={scope} audiences={{ p1: { enabled: true, audience: "team", detail: "logs" } }} canManage {...over} />);
}

beforeEach(() => {
  actions.liveSnapshot.mockReset().mockResolvedValue({ ok: true, data: snapshot({ tasks }) });
  actions.liveTask.mockReset().mockImplementation(async (key: string) => ({ ok: true, data: { ...tasks.find((t) => t.key === key), stages: [] } }));
  actions.liveTaskLogs.mockReset().mockResolvedValue({ ok: true, data: { lines: [{ line_no: 1, at: "2026-12-16T10:00:01Z", text: "decided: fix test" }], detail: "logs", next_after: null } });
});

afterEach(cleanup);

describe("TasksView", () => {
  it("lists the tasks with a count on each filter and opens the first one", async () => {
    open();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["All3", "Running1", "Done1", "Failed1"]);
    expect(screen.getByRole("button", { name: /Fix flaky checkout test/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: /Remove dead flag/ })).toHaveAttribute("aria-pressed", "false");
    expect(within(screen.getByRole("region", { name: "Task detail" })).getByText("Running")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/decided: fix test/)).toBeInTheDocument());
  });

  it("filters by status and keeps the filter in the URL", () => {
    open();
    fireEvent.click(screen.getByRole("tab", { name: /Failed/ }));
    expect(screen.getByRole("tab", { name: /Failed/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("button", { name: /Fix flaky checkout test/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Migrate date helpers/ })).toBeInTheDocument();
    expect(window.location.search).toBe("?status=failed");
    fireEvent.click(screen.getByRole("tab", { name: /All/ }));
    expect(window.location.search).toBe("");
  });

  it("opens the task and the filter named in the URL, and writes the selection back", () => {
    open("?status=done&task=b");
    expect(screen.getByRole("tab", { name: /Done/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("button", { name: /Remove dead flag/ })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("tab", { name: /All/ }));
    fireEvent.click(screen.getByRole("button", { name: /Migrate date helpers/ }));
    expect(window.location.search).toBe("?task=c");
    expect(screen.getByRole("button", { name: /Migrate date helpers/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("says a project shares status only instead of showing log lines", async () => {
    open("?task=c");
    expect(await screen.findByText("This project shares status only. Log lines stay on the machine.")).toBeInTheDocument();
    expect(actions.liveTaskLogs).not.toHaveBeenCalled();
  });

  it("shows the visibility line and the disabled cancel button", () => {
    open();
    expect(screen.getByText("Visible to My team. Detail: full logs.")).toBeInTheDocument();
    const cancel = screen.getByRole("button", { name: "Cancel task" });
    expect(cancel).toBeDisabled();
    expect(cancel).toHaveAttribute("title", "Needs Studio commands");
    expect(screen.getByRole("link", { name: "Open in Studio" })).toHaveAttribute("href", "action-studio://task/T-a");
  });

  it("names the routine that started a task", () => {
    open();
    expect(screen.getAllByText(/Routine Nightly audit/).length).toBeGreaterThan(0);
  });

  it("shows an empty state when nothing matches the filter", () => {
    open("", { snapshot: snapshot({ tasks: [task("a")] }) });
    fireEvent.click(screen.getByRole("tab", { name: /Failed/ }));
    expect(screen.getByText("No tasks here")).toBeInTheDocument();
  });

  it("asks a project manager to share when nothing is shared", () => {
    open("", { scope: { projects: [], shared: false, project: null } });
    expect(screen.getByText("Nothing is shared yet")).toBeInTheDocument();
    expect(screen.getByText("Turn on Live in a project's Settings.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open Projects" })).toHaveAttribute("href", "/projects");
    cleanup();
    open("", { scope: { projects: [], shared: false, project: null }, canManage: false });
    expect(screen.getByText("Ask a project manager to turn on Live for a project.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open Projects" })).toBeNull();
  });

  it("ticks the elapsed time of a running task once a second", async () => {
    vi.useFakeTimers({ toFake: ["Date", "setInterval", "clearInterval"] });
    vi.setSystemTime(new Date("2026-12-16T10:04:12Z"));
    open();
    expect(screen.getByText("4m 12s")).toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(screen.getByText("4m 15s")).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("labels the stream state in the header", () => {
    open();
    expect(screen.getByText("Reconnecting")).toBeInTheDocument();
  });
});
