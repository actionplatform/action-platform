import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { machine, routine, snapshot, task } from "./fixtures";

const actions = vi.hoisted(() => ({ liveSnapshot: vi.fn(), liveTask: vi.fn(), liveRoutineRuns: vi.fn() }));

vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/live/routines",
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

import { RoutinesView } from "./routines-view";

const scope = { projects: [{ id: "p1", name: "acme/storefront" }], shared: true, project: null };

const routines = [
  routine(),
  routine({ key: "r2", name: "Dependency check", schedule_label: "Every Mon 08:00", state: "paused", machine: { id: "m2", name: "build-linux-01" } }),
  routine({ key: "r3", name: "Old audit", state: "archived" }),
];

function open(search = "") {
  window.history.replaceState(null, "", `/live/routines${search}`);

  return render(<RoutinesView snapshot={snapshot({ routines, tasks: [task("a", { source: { kind: "routine", routine_key: "r1" } })], machines: [machine()] })} scope={scope} canManage />);
}

beforeEach(() => {
  actions.liveRoutineRuns.mockReset().mockResolvedValue({ ok: true, data: [
    { run_id: "x1", status: "finished", task_ids: ["T-1", "T-2", "T-3"], reason: null, at: "2026-12-16T02:00:00Z" },
    { run_id: "x2", status: "skipped", task_ids: [], reason: "previous run active", at: "2026-12-15T02:00:00Z" },
  ] });
});

afterEach(cleanup);

describe("RoutinesView", () => {
  it("lists routines with their state and hides archived ones", () => {
    open();
    const list = within(screen.getByRole("region", { name: "Routines" }));
    expect(list.getByText("Nightly audit")).toBeInTheDocument();
    expect(list.getByText("Running")).toBeInTheDocument();
    expect(list.getByText("Paused")).toBeInTheDocument();
    expect(list.queryByText("Old audit")).toBeNull();
    expect(list.getByText("Every Mon 08:00")).toBeInTheDocument();
  });

  it("shows archived routines on request", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: "Show archived (1)" }));
    expect(screen.getByText("Old audit")).toBeInTheDocument();
    expect(window.location.search).toBe("?archived=1");
  });

  it("shows the routine without a prompt box, read only, with its recent runs", async () => {
    open();
    const detail = within(screen.getByRole("region", { name: "Routine detail" }));
    expect(detail.getByText("Every day 02:00")).toBeInTheDocument();
    expect(detail.getByText("Safe")).toBeInTheDocument();
    expect(detail.getByText("storefront")).toBeInTheDocument();
    expect(detail.getByText("test-hygiene")).toBeInTheDocument();
    expect(detail.getByText("acme-laptop")).toBeInTheDocument();
    expect(detail.getByText("Edited in Action Studio. Read only here.")).toBeInTheDocument();
    expect(await detail.findByText("Finished, 3 tasks")).toBeInTheDocument();
    expect(detail.getByText("Skipped, previous run active")).toBeInTheDocument();
    const run = detail.getByRole("button", { name: "Run now" });
    expect(run).toBeDisabled();
    expect(run).toHaveAttribute("title", "Needs Studio commands");
  });

  it("opens the routine of the URL and loads its runs", async () => {
    open("?routine=r2");
    expect(screen.getByRole("button", { name: /Dependency check/ })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(actions.liveRoutineRuns).toHaveBeenCalledWith("r2"));
  });
});
