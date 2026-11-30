import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { JobRow } from "@/lib/v1";

const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn() }));
const actions = vi.hoisted(() => ({ runStatus: vi.fn(), runsStatus: vi.fn(), startDeploy: vi.fn(), controlDeployment: vi.fn(), deployFixPrompt: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/deployments", useSearchParams: () => new URLSearchParams() }));
vi.mock("./actions", () => actions);
vi.mock("@/features/jobs", () => ({ LiveLog: () => null }));

import { DeploymentView } from "./deployment-view";
import { DeploymentsTable } from "./deployments-table";
import type { RolloutView } from "./rollout-panel";

const job = (status: string): JobRow => ({ id: "j1", kind: "deploy", status, attempts: 1, no_worker: false, created_at: "2026-11-28T10:00:00Z", updated_at: "2026-11-28T10:00:00Z", started_at: "2026-11-28T10:00:00Z" });

const rollout = (status: string): RolloutView => ({ id: "d1", target: "lambda", status, strategy: "canary", steps: [{ id: "s0", position: 0, kind: "shift", status: "running" }] });

const ok = (jobStatus: string, rollouts: RolloutView[]) => ({ ok: true as const, data: { jobStatus, rollouts } });

function view(status: string, rollouts: RolloutView[]) {
  return render(<DeploymentView job={job(status)} base="/projects/p/apps/a" projectId="p" appId="a" registryId="r" canDeploy={false} rollouts={rollouts} />);
}

async function tick(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

function hide(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
}

beforeEach(() => {
  vi.useFakeTimers();
  Object.values(actions).forEach((f) => f.mockReset());
  router.refresh.mockClear();
  hide(false);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("deployment view polling", () => {
  it("reads a small status every four seconds without refreshing the route", async () => {
    actions.runStatus.mockResolvedValue(ok("running", [rollout("running")]));
    view("running", [rollout("running")]);
    await tick(12000);
    expect(actions.runStatus).toHaveBeenCalledTimes(3);
    expect(actions.runStatus).toHaveBeenCalledWith("p", "a", "j1");
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("refreshes the route when the rollout changes state", async () => {
    actions.runStatus.mockResolvedValue(ok("running", [rollout("running")]));
    view("running", [rollout("running")]);
    await tick(4000);
    actions.runStatus.mockResolvedValue(ok("done", [rollout("success")]));
    await tick(4000);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("backs off to thirty seconds while the rollout is paused", async () => {
    actions.runStatus.mockResolvedValue(ok("running", [rollout("paused")]));
    view("running", [rollout("paused")]);
    await tick(29000);
    expect(actions.runStatus).not.toHaveBeenCalled();
    await tick(1000);
    expect(actions.runStatus).toHaveBeenCalledTimes(1);
  });

  it("backs off while the rollout awaits approval", async () => {
    actions.runStatus.mockResolvedValue(ok("running", [rollout("awaiting_approval")]));
    view("running", [rollout("awaiting_approval")]);
    await tick(20000);
    expect(actions.runStatus).not.toHaveBeenCalled();
  });

  it("does not poll a finished run", async () => {
    view("done", [rollout("success")]);
    await tick(60000);
    expect(actions.runStatus).not.toHaveBeenCalled();
  });

  it("pauses while the tab is hidden and reads again when it is visible", async () => {
    actions.runStatus.mockResolvedValue(ok("running", [rollout("running")]));
    view("running", [rollout("running")]);
    act(() => hide(true));
    await tick(20000);
    expect(actions.runStatus).not.toHaveBeenCalled();
    await act(async () => { hide(false); });
    expect(actions.runStatus).toHaveBeenCalledTimes(1);
  });
});

describe("deployments table polling", () => {
  const page = (status: string) => ({ items: [job(status)], total: 1, page: 1, per: 10 });
  const table = (status: string, rollouts: Record<string, { strategy: string; status: string }> = {}) =>
    render(<DeploymentsTable page={page(status)} projectId="p" appId="a" registryId="r" canDeploy={false} base="/projects/p/apps/a" rollouts={rollouts} />);

  it("refreshes only when a run changes state", async () => {
    actions.runsStatus.mockResolvedValue({ ok: true, data: { jobs: [{ id: "j1", status: "running" }], rollouts: {} } });
    table("running");
    await tick(8000);
    expect(actions.runsStatus).toHaveBeenCalledWith("p", "a", "r", 1, 10);
    expect(router.refresh).not.toHaveBeenCalled();
    actions.runsStatus.mockResolvedValue({ ok: true, data: { jobs: [{ id: "j1", status: "done" }], rollouts: {} } });
    await tick(4000);
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("backs off while the only live run is paused", async () => {
    actions.runsStatus.mockResolvedValue({ ok: true, data: { jobs: [{ id: "j1", status: "running" }], rollouts: { j1: { strategy: "canary", status: "paused" } } } });
    table("running", { j1: { strategy: "canary", status: "paused" } });
    await tick(29000);
    expect(actions.runsStatus).not.toHaveBeenCalled();
    await tick(1000);
    expect(actions.runsStatus).toHaveBeenCalledTimes(1);
  });
});
