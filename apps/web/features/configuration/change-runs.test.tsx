import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Grants } from "@/lib/permissions";
import type { ChangeRunRow } from "@/lib/v1";

const actions = vi.hoisted(() => ({ mergeChangeRun: vi.fn(), setChangeFlow: vi.fn() }));
const refresh = vi.hoisted(() => vi.fn());
vi.mock("./actions", () => actions);
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh }) }));

import { ChangeFlowCard } from "./change-flow-card";
import { ChangeRunCard } from "./change-run-card";
import { mergeBlocker, needsAttention, startBlocker, timelineOf } from "./change-runs";

const ALL: Grants = { "org.manage": true, "project.manage": true, "team.manage": true, "app.release": true, "app.configure": true, "app.flow": true, "app.sync": true, "secrets.view": true, "secrets.write": true, "secrets.delete": true, "secrets.token": true, "secrets.audit": true };
const DEVELOPER: Grants = { ...ALL, "org.manage": false, "project.manage": false, "team.manage": false, "app.release": false };

const ev = (step: string, detail = "") => ({ at: "2026-11-29T10:00:00", step, detail });

function run(patch: Partial<ChangeRunRow> = {}): ChangeRunRow {
  return {
    id: "run1", mode: "automatic", status: "waiting_ci", reason: null, title: "Apply the aws-lambda deploy overlay", overlay: "aws-lambda",
    files: ["platform.toml"], base: "develop", branch: "chore/12-aws-lambda", head_sha: "abc", merge_sha: "",
    issue: { number: 12, url: "https://github.com/acme/demo/issues/12" }, pull_request: { number: 90, url: "https://github.com/acme/demo/pull/90" },
    release: false, scope: null, release_tag: null, release_job: null, deploy_job: null, mergeable: false,
    events: [ev("issue", "#12"), ev("branch", "chore/12-aws-lambda from develop"), ev("commit", "abc"), ev("pull_request", "#90"), ev("ci", "abc")],
    created_at: "2026-11-29T10:00:00", finished_at: null, ...patch,
  };
}

const states = (r: ChangeRunRow) => timelineOf(r).map((s) => `${s.id}:${s.state}`);

describe("timelineOf", () => {
  it("shows CI as the current step while the run waits on it", () => {
    expect(states(run())).toEqual(["issue:done", "branch:done", "commit:done", "pull_request:done", "ci:current", "merged:todo"]);
  });

  it("stops at CI when it fails, with the reason", () => {
    const r = run({ status: "blocked", reason: "CI failed on abc: #90 stays open", mergeable: true, events: [...run().events, ev("ci_failed", "CI failed on abc: #90 stays open")] });
    expect(states(r)).toContain("ci:stopped");
    expect(timelineOf(r).find((s) => s.id === "ci")?.detail).toBe("CI failed on abc: #90 stays open");
  });

  it("adds release and deploy when the run asks for them", () => {
    const r = run({ status: "releasing", release: true, scope: "prod", events: [...run().events, ev("ci_passed", "abc"), ev("merged", "#90"), ev("release", "patch from develop")] });
    expect(states(r).slice(-4)).toEqual(["ci:done", "merged:done", "release:current", "deploy:todo"]);
  });

  it("marks CI skipped when an app without CI merges with no check", () => {
    const r = run({ status: "done", events: [...run().events.slice(0, 4), ev("merged", "#90"), ev("done", "#90 is merged")] });
    expect(states(r)).toContain("ci:skipped");
  });

  it("stops a manual run's merge when a review is missing", () => {
    const r = run({ mode: "manual", status: "blocked", events: [...run().events.slice(0, 4), ev("merge_blocked", "#90 cannot be merged: 1 approving review required")] });
    expect(states(r)).toContain("merged:stopped");
  });
});

describe("needsAttention", () => {
  it("drops a finished run and keeps every other status", () => {
    expect(needsAttention(run({ status: "done" }))).toBe(false);
    for (const status of ["queued", "running", "waiting_ci", "releasing", "deploying", "open", "blocked", "failed"] as const) {
      expect(needsAttention(run({ status }))).toBe(true);
    }
  });
});

describe("blockers", () => {
  it("a developer opens a manual run but not an automatic one", () => {
    expect(startBlocker(DEVELOPER, "manual", false)).toBeNull();
    expect(startBlocker(DEVELOPER, "automatic", false)).toMatch(/can release/);
  });

  it("a viewer cannot start a run", () => {
    expect(startBlocker({ ...DEVELOPER, "app.configure": false, "app.flow": false }, "manual", false)).toMatch(/configuration/);
  });

  it("merging needs app.release and a clean plan", () => {
    const open = run({ mode: "manual", status: "open", mergeable: true });
    expect(mergeBlocker(DEVELOPER, open, [])).toMatch(/can release/);
    expect(mergeBlocker(ALL, open, ["CI is pending"])).toBe("CI is pending");
    expect(mergeBlocker(ALL, open, [])).toBeNull();
  });
});

describe("ChangeRunCard", () => {
  afterEach(cleanup);
  beforeEach(() => vi.clearAllMocks());

  it("lists the merge plan's problems and keeps Merge disabled", async () => {
    actions.mergeChangeRun.mockResolvedValue({ ok: true, data: { plan: { problems: ["1 approving review required"] } } });
    render(<ChangeRunCard projectId="p1" appId="a1" can={ALL} run={run({ mode: "manual", status: "open", mergeable: true })} />);

    expect(await screen.findByText("1 approving review required")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Merge/ })).toBeDisabled();
    expect(actions.mergeChangeRun).toHaveBeenCalledWith("p1", "a1", "run1", true);
  });

  it("merges once the plan is ok", async () => {
    actions.mergeChangeRun.mockResolvedValueOnce({ ok: true, data: { plan: { problems: [] } } }).mockResolvedValueOnce({ ok: true, data: { plan: { problems: [], merged: true } } });
    render(<ChangeRunCard projectId="p1" appId="a1" can={ALL} run={run({ mode: "manual", status: "open", mergeable: true })} />);

    await waitFor(() => expect(screen.getByRole("button", { name: /Merge/ })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: /Merge/ }));
    await waitFor(() => expect(actions.mergeChangeRun).toHaveBeenLastCalledWith("p1", "a1", "run1", false));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("disables Merge with the reason for a role that cannot release", () => {
    render(<ChangeRunCard projectId="p1" appId="a1" can={DEVELOPER} run={run({ mode: "manual", status: "open", mergeable: true })} />);

    expect(screen.getByRole("button", { name: /Merge/ })).toBeDisabled();
    expect(screen.getByText(/merging needs a role that can release/)).toBeInTheDocument();
    expect(actions.mergeChangeRun).not.toHaveBeenCalled();
  });

  it("offers Release and Deploy once a manual run is merged", () => {
    render(<ChangeRunCard projectId="p1" appId="a1" can={ALL} run={run({ mode: "manual", status: "done", events: [...run().events.slice(0, 4), ev("merged", "#90"), ev("done", "#90 is merged")] })} />);

    expect(screen.getByRole("link", { name: "Release" })).toHaveAttribute("href", "/projects/p1/apps/a1/releases");
    expect(screen.getByRole("link", { name: "Deploy" })).toHaveAttribute("href", "/projects/p1/apps/a1/deployments");
  });
});

describe("ChangeFlowCard", () => {
  afterEach(cleanup);

  it("an admin switches the default to automatic", async () => {
    actions.setChangeFlow.mockResolvedValue({ ok: true, data: "automatic" });
    render(<ChangeFlowCard initial="manual" canManage />);

    fireEvent.click(screen.getByRole("radio", { name: "Automatic" }));
    await waitFor(() => expect(actions.setChangeFlow).toHaveBeenCalledWith("automatic"));
    expect(await screen.findByRole("status")).toHaveTextContent(/merges the pull request/);
  });

  it("others only read it", () => {
    render(<ChangeFlowCard initial="manual" canManage={false} />);
    expect(screen.queryByRole("radio")).toBeNull();
    expect(screen.getByText("Manual")).toBeInTheDocument();
  });
});
