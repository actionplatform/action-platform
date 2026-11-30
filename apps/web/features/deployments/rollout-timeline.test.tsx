import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/features/jobs", () => ({
  LiveLog: ({ jobId, live, title }: { jobId: string; live: boolean; title: string }) => <div data-testid="log" data-job={jobId} data-live={String(live)}>{title}</div>,
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));
vi.mock("./actions", () => ({ controlDeployment: vi.fn(async () => ({ ok: true })) }));

import { RolloutPanel, type RolloutView } from "./rollout-panel";
import { StepTimeline } from "./step-timeline";
import { type DeploymentStep, timelineOf } from "./strategies";

afterEach(cleanup);

const step = (position: number, kind: string, status: string, extra: Partial<DeploymentStep> = {}): DeploymentStep => ({ id: `s${position}`, position, kind, status, ...extra });

function canary(statuses: string[]): DeploymentStep[] {
  const plan: [string, Record<string, unknown>?][] = [
    ["deploy_new", { weight: 0 }],
    ["shift", { weight: 10 }], ["pause", { seconds: 60 }], ["health"],
    ["shift", { weight: 20 }], ["pause", { seconds: 60 }], ["health"],
    ["shift", { weight: 50 }], ["pause", { seconds: 60 }], ["health"],
    ["shift", { weight: 100 }], ["health"],
    ["pause", { seconds: 300, reason: "bake" }],
    ["retire_old"],
  ];
  return plan.map(([kind, params], i) => step(i, kind, statuses[i] ?? "pending", { params: params ?? null, job_id: statuses[i] && statuses[i] !== "pending" ? `job-${i}` : null }));
}

const active = () => canary(["succeeded", "running"]);
const steps = () => within(screen.getByRole("list", { name: "Deployment steps" }));

function reachable(): number {
  for (let again = true; again; ) {
    const closed = steps().queryAllByRole("button").filter((b) => b.getAttribute("aria-expanded") === "false" && /target|Traffic shifts/.test(b.textContent ?? "") && !/^Shift traffic/.test(b.textContent ?? ""));
    again = closed.length > 0;
    for (const b of closed) fireEvent.click(b);
  }
  return steps().getAllByRole("listitem").filter((li) => !["group", "cycle"].includes(li.getAttribute("data-status") ?? "")).length;
}

describe("rollout timeline", () => {
  it("opens the running step on its live log and shows its target", () => {
    render(<StepTimeline steps={active()} />);
    const shift = screen.getByRole("button", { name: /Shift traffic.*10% target/ });
    expect(shift).toHaveAttribute("aria-expanded", "true");
    const log = screen.getByTestId("log");
    expect(log).toHaveAttribute("data-job", "job-1");
    expect(log).toHaveAttribute("data-live", "true");
  });

  it("groups the repeated cycles under an open Traffic shifts, collapsed per target", () => {
    render(<StepTimeline steps={active()} />);
    expect(screen.getByRole("button", { name: /Traffic shifts/ })).toHaveAttribute("aria-expanded", "true");
    for (const w of [20, 50, 100]) expect(screen.getByRole("button", { name: new RegExp(`^${w}% target`) })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /^10% target/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /^50% target\s*Shift traffic · Wait · Health check$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^100% target\s*Shift traffic · Health check$/ })).toBeInTheDocument();
    const top = steps().getAllByRole("listitem").filter((li) => li.parentElement === screen.getByRole("list", { name: "Deployment steps" }));
    expect(top.map((li) => li.getAttribute("data-status"))).toEqual(["succeeded", "group", "pending", "pending"]);
    expect(screen.getByText("5m · bake")).toBeInTheDocument();
    expect(screen.queryByText("Skipped")).not.toBeInTheDocument();
  });

  it("expands a target to its real steps in order", () => {
    render(<StepTimeline steps={active()} />);
    fireEvent.click(screen.getByRole("button", { name: /^50% target/ }));
    const inner = within(screen.getByRole("list", { name: "50% target steps" })).getAllByRole("listitem");
    expect(inner.map((li) => li.textContent?.replace(/\s+/g, " ").trim())).toEqual(["Shift traffic50% target", "Wait1m", "Health check"]);
  });

  it("puts every toggle in the tab order as a native button with its state", () => {
    render(<StepTimeline steps={active()} />);
    const toggles = steps().getAllByRole("button");
    expect(toggles.map((b) => b.tagName)).toEqual(toggles.map(() => "BUTTON"));
    for (const b of toggles) {
      expect(b).toHaveAttribute("type", "button");
      expect(b).not.toHaveAttribute("tabindex", "-1");
      expect(b).toHaveAttribute("aria-expanded");
      b.focus();
      expect(b).toHaveFocus();
    }
  });

  it("expands and collapses steps, the group and a target with Enter and Space", async () => {
    const user = userEvent.setup();
    render(<StepTimeline steps={active()} />);
    await user.tab();
    const deploy = screen.getByRole("button", { name: /Deploy new version/ });
    expect(deploy).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(deploy).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByTestId("log").map((l) => l.getAttribute("data-job"))).toContain("job-0");
    await user.keyboard(" ");
    expect(deploy).toHaveAttribute("aria-expanded", "false");
    await user.tab();
    const group = screen.getByRole("button", { name: /Traffic shifts/ });
    expect(group).toHaveFocus();
    await user.tab();
    const target = screen.getByRole("button", { name: /^10% target/ });
    expect(target).toHaveFocus();
    await user.keyboard(" ");
    expect(target).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
    await user.keyboard("{Enter}");
    expect(target).toHaveAttribute("aria-expanded", "true");
    group.focus();
    await user.keyboard(" ");
    expect(group).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("20% target")).not.toBeInTheDocument();
  });

  it("keeps what the person opened or closed across a refresh", () => {
    const { rerender } = render(<StepTimeline steps={canary(["succeeded", "running"])} />);
    fireEvent.click(screen.getByRole("button", { name: /^10% target/ }));
    fireEvent.click(screen.getByRole("button", { name: /Deploy new version/ }));
    fireEvent.click(screen.getByRole("button", { name: /^50% target/ }));
    rerender(<StepTimeline steps={canary(["succeeded", "running"])} />);
    expect(screen.getByRole("button", { name: /^10% target/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /Deploy new version/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /^50% target/ })).toHaveAttribute("aria-expanded", "true");
    rerender(<StepTimeline steps={canary(["succeeded", "succeeded", "succeeded", "succeeded", "running"])} />);
    expect(screen.getByRole("button", { name: /^10% target/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /^20% target/ })).toHaveAttribute("aria-expanded", "true");
  });

  it("keeps a completed rollout's cycles collapsed and every step reachable", () => {
    const done = canary(Array(14).fill("succeeded"));
    render(<StepTimeline steps={done} />);
    for (const w of [10, 20, 50, 100]) expect(screen.getByRole("button", { name: new RegExp(`^${w}% target`) })).toHaveAttribute("aria-expanded", "false");
    expect(reachable()).toBe(14);
  });

  it("opens the failing cycle and leaves every step reachable", () => {
    const failed = canary(["succeeded", "succeeded", "succeeded", "failed"]);
    failed[3].result = { ok: false, detail: "p95 above budget" };
    render(<StepTimeline steps={failed} />);
    expect(screen.getByRole("button", { name: /^10% target/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /^20% target/ })).toHaveAttribute("aria-expanded", "false");
    expect(steps().getAllByRole("listitem").find((li) => li.getAttribute("data-status") === "failed")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /^Health check/ }));
    expect(screen.getByTestId("log")).toHaveAttribute("data-live", "false");
    expect(screen.getByText("p95 above budget")).toBeInTheDocument();
    expect(reachable()).toBe(14);
  });

  it("shows a partial execution with its skipped and pending steps on their own rows", () => {
    const partial = canary(["succeeded", "succeeded", "succeeded", "succeeded", "skipped", "skipped", "skipped", "pending"]);
    partial[4].result = { detail: "operator skipped" };
    render(<StepTimeline steps={partial} />);
    expect(screen.queryByText("Skipped")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^20% target/ }));
    expect(screen.getByText("operator skipped")).toBeInTheDocument();
    expect(reachable()).toBe(14);
  });

  it("says once that every step of the group was skipped for the same reason", () => {
    const reason = "the new version already serves all traffic: no previous version to shift traffic from";
    const skipped = canary(["succeeded", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped", "skipped"]);
    for (let i = 1; i <= 11; i++) skipped[i].result = { detail: reason };
    render(<StepTimeline steps={skipped} />);
    expect(screen.getAllByText("Skipped")).toHaveLength(1);
    expect(screen.getAllByText(reason)).toHaveLength(1);
    for (const w of [10, 20, 50, 100]) fireEvent.click(screen.getByRole("button", { name: new RegExp(`^${w}% target`) }));
    expect(screen.getAllByText(reason)).toHaveLength(1);
    expect(reachable()).toBe(14);
  });

  it("keeps a single cycle and other strategies flat", () => {
    expect(timelineOf([step(0, "deploy_new", "running"), step(1, "retire_old", "pending")]).every((i) => i.type === "step")).toBe(true);
    expect(timelineOf([step(0, "shift", "running", { params: { weight: 50 } }), step(1, "pause", "pending", { params: { seconds: 5 } }), step(2, "shift", "pending", { params: { weight: 100 } })])[0]).toMatchObject({ type: "shifts" });
    expect(timelineOf([step(0, "shift", "running", { params: { weight: 100 } }), step(1, "health", "pending")]).every((i) => i.type === "step")).toBe(true);
    expect(timelineOf([step(0, "replace", "running", { params: { upto: 25 } }), step(1, "replace", "pending", { params: { upto: 50 } })]).every((i) => i.type === "step")).toBe(true);
    render(<StepTimeline steps={[step(0, "deploy_new", "succeeded"), step(1, "health", "succeeded"), step(2, "shift", "succeeded", { params: { weight: 100 } }), step(3, "retire_old", "succeeded")]} />);
    expect(screen.queryByRole("button", { name: /Traffic shifts/ })).not.toBeInTheDocument();
    expect(steps().getAllByRole("listitem")).toHaveLength(4);
  });
});

describe("rollout panel", () => {
  const view = (extra: Partial<RolloutView> = {}): RolloutView => ({ id: "d1", target: "lambda", status: "running", strategy: "canary", strategy_config: { steps: [{ weight: 10, pause_seconds: 60 }, { weight: 100, pause_seconds: 0 }] }, safety: { bake_seconds: 300 }, steps: active(), ...extra });

  it("shows the progress with the provider's live split as text", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ traffic: { current_version: "41", new_version: "42", current_percent: 90, new_percent: 10, observed: true } })} canDeploy />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "7");
    const bar = screen.getByRole("region", { name: "Rollout progress" });
    expect(bar).toHaveTextContent(/Traffic: new 10% · current 90%/);
    expect(bar).not.toHaveTextContent("estimated");
    expect(screen.getAllByText("10% target").length).toBeGreaterThan(0);
    expect(screen.getByText("5m bake", { exact: false })).toBeInTheDocument();
  });

  it("labels the backend's split as estimated when the provider did not report it", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ traffic: { current_release: "0.1.0", new_release: "0.1.1", current_percent: 90, new_percent: 10, observed: false } })} canDeploy />);
    expect(screen.getByRole("region", { name: "Rollout progress" })).toHaveTextContent(/Traffic: new 10% · current 90% · estimated/);
  });

  it("derives the split from the steps when the backend sends none", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ steps: canary(["succeeded", "succeeded", "running"]) })} canDeploy />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "14");
    expect(screen.getByRole("region", { name: "Rollout progress" })).toHaveTextContent(/Traffic: new 10% · current 90% · estimated/);
  });

  it("shows a target only on traffic shifts, never on deploy, retire or rollback", () => {
    render(<StepTimeline steps={[
      step(0, "deploy_new", "succeeded", { params: { weight: 0 }, target_percent: 0 }),
      step(1, "shift", "running", { params: { weight: 10 }, target_percent: 10 }),
      step(2, "rollback", "pending", { target_percent: 0 }),
      step(3, "retire_old", "pending", { target_percent: 100 }),
    ]} />);
    expect(screen.getAllByText(/% target$/).map((t) => t.textContent)).toEqual(["10% target"]);
    for (const name of ["Deploy new version", "Roll back", "Retire old version"]) {
      expect(screen.getByText(name).parentElement).not.toHaveTextContent("target");
    }
  });

  it("prefers the step target the backend sends", () => {
    const found = active();
    found[1] = { ...found[1], target_percent: 15 };
    render(<StepTimeline steps={found} />);
    expect(screen.getAllByText("15% target").length).toBeGreaterThan(0);
  });

  it("keeps Pause and Abort on a running rollout", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view()} canDeploy />);
    expect(screen.getByRole("button", { name: "Pause" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Abort" })).toBeEnabled();
  });
});
