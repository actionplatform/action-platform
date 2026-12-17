import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FakeSource } from "./fake-source";
import { machine, many, routine, snapshot, step, task } from "./fixtures";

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

afterEach(() => {
  cleanup();
  FakeSource.all = [];
});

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

  describe("steps", () => {
    const steps = [
      step("S-1", { title: "Check the changelog", status: "done", output: "all clear" }),
      step("S-2", { title: "Open the issue", status: "waiting", effect: "externalReversible" }),
      step("S-3", { title: "Publish the release", status: "failed", effect: "externalIrreversible", error: "no access", app_name: "api" }),
    ];

    function withSteps(list = steps, search = "") {
      actions.liveTask.mockImplementation(async (key: string) => ({ ok: true, data: { ...tasks.find((t) => t.key === key), stages: [], steps: list } }));
      actions.liveTaskLogs.mockResolvedValue({
        ok: true,
        data: {
          lines: [
            { line_no: 1, at: "2026-12-16T10:00:01Z", text: "task line" },
            { line_no: 2, at: "2026-12-16T10:00:02Z", text: "ran the check", step_id: "S-1" },
          ],
          detail: "logs",
          next_after: null,
        },
      });

      return open(search);
    }

    it("lists the steps in order with status, effect and the app when there is more than one", async () => {
      withSteps();
      const list = await screen.findByRole("region", { name: "Steps" });
      const items = within(list).getAllByRole("listitem");
      expect(items.map((i) => /Step|Check the changelog|Open the issue|Publish the release/.exec(i.textContent ?? "")?.[0])).toEqual(["Check the changelog", "Open the issue", "Publish the release"]);
      expect(within(items[0]).getByText("Done")).toBeInTheDocument();
      expect(within(items[1]).getByText("Needs approval")).toBeInTheDocument();
      expect(within(items[1]).getByText("External reversible")).toBeInTheDocument();
      expect(within(items[2]).getByText("External irreversible")).toBeInTheDocument();
      expect(within(items[2]).getByText("api")).toBeInTheDocument();
      expect(within(items[0]).getByText("storefront")).toBeInTheDocument();
    });

    it("hides the app when every step belongs to one", async () => {
      withSteps([step("S-1", { title: "Only step" })]);
      const list = await screen.findByRole("region", { name: "Steps" });
      expect(within(list).queryByText("storefront")).toBeNull();
    });

    it("expands a step to its output, error and its own log lines, kept out of the task log", async () => {
      withSteps();
      const list = await screen.findByRole("region", { name: "Steps" });
      await waitFor(() => expect(screen.getByText(/task line/)).toBeInTheDocument());
      fireEvent.click(within(list).getByRole("button", { name: /Check the changelog/ }));
      expect(within(list).getByText("all clear")).toBeInTheDocument();
      expect(within(list).getByText(/ran the check/)).toBeInTheDocument();
      expect(screen.getAllByText(/ran the check/)).toHaveLength(1);
      fireEvent.click(within(list).getByRole("button", { name: /Publish the release/ }));
      expect(within(list).getByRole("alert")).toHaveTextContent("no access");
    });

    it("shows no steps section for a task without steps", async () => {
      open();
      await waitFor(() => expect(screen.getByText(/decided: fix test/)).toBeInTheDocument());
      expect(screen.queryByRole("region", { name: "Steps" })).toBeNull();
    });

    it("says log lines stay on the machine for a status-only project", async () => {
      withSteps(steps, "?task=c");
      const list = await screen.findByRole("region", { name: "Steps" });
      fireEvent.click(within(list).getAllByRole("button")[0]);
      expect(within(list).getByText("This project shares status only. Log lines stay on the machine.")).toBeInTheDocument();
    });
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

  describe("paging", () => {
    const crowd = many(25, (n) => task(`t${String(n).padStart(2, "0")}`, { title: `Crowd ${String(n).padStart(2, "0")}`, status: n <= 20 ? "running" : "done" }));

    function crowded(search = "") {
      return open(search, { snapshot: snapshot({ tasks: crowd, routines: [routine()], machines: [machine()] }) });
    }

    function titles() {
      return within(screen.getByRole("region", { name: "Tasks" })).getAllByRole("button").map((b) => /Crowd \d+/.exec(b.textContent ?? "")?.[0]).filter(Boolean);
    }

    it("shows the first ten tasks with a footer", () => {
      crowded();
      expect(titles()).toHaveLength(10);
      expect(titles()[0]).toBe("Crowd 01");
      expect(screen.getByText("1–10 of 25 tasks")).toBeInTheDocument();
      expect(screen.getByText("1 / 3")).toBeInTheDocument();
    });

    it("reads the page and per-page size from the URL", () => {
      crowded("?tasks_page=3");
      expect(titles()).toHaveLength(5);
      expect(titles()[0]).toBe("Crowd 21");
      expect(screen.getByText("21–25 of 25 tasks")).toBeInTheDocument();
      cleanup();
      crowded("?tasks_per=25");
      expect(titles()).toHaveLength(25);
    });

    it("hides the footer when the list fits one page", () => {
      open();
      expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
    });

    it("resets the page to 1 when the filter changes", () => {
      crowded("?tasks_page=3");
      fireEvent.click(screen.getByRole("tab", { name: /Done/ }));
      expect(window.location.search).toBe("?status=done");
      expect(titles()).toHaveLength(5);
      expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
    });

    it("keeps the selected task open when it sits on another page", () => {
      crowded("?task=t25");
      expect(titles()).not.toContain("Crowd 25");
      expect(within(screen.getByRole("region", { name: "Task detail" })).getByText("Crowd 25")).toBeInTheDocument();
    });

    it("clamps to the last page when finished tasks leave the filtered list", () => {
      vi.stubGlobal("EventSource", FakeSource);
      crowded("?status=running&tasks_page=2");
      act(() => FakeSource.all[0].open());
      expect(screen.getByText("11–20 of 20 tasks")).toBeInTheDocument();
      act(() => {
        for (let n = 11; n <= 20; n++) FakeSource.all[0].emit("task.finished", { task_key: `t${n}`, outcome: "done" }, String(n));
      });
      expect(screen.queryByText(/of 10 tasks/)).toBeNull();
      expect(titles()).toHaveLength(10);
      expect(titles()[0]).toBe("Crowd 01");
      vi.unstubAllGlobals();
    });

    it("repaginates when a stream event changes the list", () => {
      vi.stubGlobal("EventSource", FakeSource);
      crowded("?status=running");
      act(() => FakeSource.all[0].open());
      expect(screen.getByText("1–10 of 20 tasks")).toBeInTheDocument();
      act(() => FakeSource.all[0].emit("task.finished", { task_key: "t02", outcome: "failed" }, "1"));
      expect(screen.getByText("1–10 of 19 tasks")).toBeInTheDocument();
      expect(titles()).not.toContain("Crowd 02");
      expect(titles()[1]).toBe("Crowd 03");
      vi.unstubAllGlobals();
    });
  });
});
