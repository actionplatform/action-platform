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

describe("rollout timeline", () => {
  it("opens the running step on its live log and shows its target", () => {
    render(<StepTimeline steps={active()} />);
    const shift = screen.getByRole("button", { name: /Shift traffic.*10% target/ });
    expect(shift).toHaveAttribute("aria-expanded", "true");
    const log = screen.getByTestId("log");
    expect(log).toHaveAttribute("data-job", "job-1");
    expect(log).toHaveAttribute("data-live", "true");
  });

  it("groups the remaining repetitive shifts, collapsed, and keeps the final steps visible", () => {
    render(<StepTimeline steps={active()} />);
    const group = screen.getByRole("button", { name: /Remaining traffic shifts\s*· 20%–100%/ });
    expect(group).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("20% target")).not.toBeInTheDocument();
    expect(screen.getByText("Retire old version")).toBeInTheDocument();
    expect(screen.getByText("5m · bake")).toBeInTheDocument();
    const top = steps().getAllByRole("listitem").filter((li) => li.parentElement === screen.getByRole("list", { name: "Deployment steps" }));
    expect(top.map((li) => li.getAttribute("data-status"))).toEqual(["succeeded", "running", "pending", "pending", "group", "pending", "pending"]);
  });

  it("expands the group to every shift, wait and health check in order", () => {
    render(<StepTimeline steps={active()} />);
    fireEvent.click(screen.getByRole("button", { name: /Remaining traffic shifts/ }));
    const inner = within(screen.getByRole("list", { name: "Remaining traffic shifts 20%–100%" })).getAllByRole("listitem");
    expect(inner.map((li) => li.textContent?.replace(/\s+/g, " ").trim())).toEqual([
      "Shift traffic20% target", "Wait1m", "Health check",
      "Shift traffic50% target", "Wait1m", "Health check",
      "Shift traffic100% target", "Health check",
    ]);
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

  it("expands and collapses steps and the group with Enter and Space", async () => {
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
    const shift = screen.getByRole("button", { name: /Shift traffic.*10% target/ });
    expect(shift).toHaveFocus();
    await user.keyboard(" ");
    expect(shift).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
    await user.tab();
    const group = screen.getByRole("button", { name: /Remaining traffic shifts/ });
    expect(group).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(group).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("20% target")).toBeInTheDocument();
    await user.keyboard(" ");
    expect(group).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("20% target")).not.toBeInTheDocument();
  });

  it("keeps what the person opened or closed across a refresh", () => {
    const { rerender } = render(<StepTimeline steps={canary(["succeeded", "running"])} />);
    fireEvent.click(screen.getByRole("button", { name: /Shift traffic.*10% target/ }));
    fireEvent.click(screen.getByRole("button", { name: /Deploy new version/ }));
    fireEvent.click(screen.getByRole("button", { name: /Remaining traffic shifts/ }));
    rerender(<StepTimeline steps={canary(["succeeded", "running"])} />);
    expect(screen.getByRole("button", { name: /Shift traffic.*10% target/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /Deploy new version/ })).toHaveAttribute("aria-expanded", "true");
    rerender(<StepTimeline steps={canary(["succeeded", "succeeded", "succeeded", "succeeded", "running"])} />);
    expect(screen.getByRole("button", { name: /Shift traffic.*10% target/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /Deploy new version/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /Shift traffic.*20% target/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /Remaining traffic shifts\s*· 50%–100%/ })).toHaveAttribute("aria-expanded", "true");
  });

  it("lists every step of a completed rollout with no group", () => {
    const done = canary(Array(14).fill("succeeded"));
    render(<StepTimeline steps={done} />);
    expect(screen.queryByRole("button", { name: /Remaining/ })).not.toBeInTheDocument();
    expect(steps().getAllByRole("listitem")).toHaveLength(14);
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
  });

  it("shows a failed step and leaves the steps after it reachable", () => {
    const failed = canary(["succeeded", "succeeded", "succeeded", "failed"]);
    failed[3].result = { ok: false, detail: "p95 above budget" };
    render(<StepTimeline steps={failed} />);
    expect(steps().getAllByRole("listitem").find((li) => li.getAttribute("data-status") === "failed")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Health check/ }));
    expect(screen.getByTestId("log")).toHaveAttribute("data-live", "false");
    expect(screen.getByText("p95 above budget")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Remaining traffic shifts\s*· 20%–100%/ }));
    expect(screen.getByText("100% target")).toBeInTheDocument();
  });

  it("groups only a repetitive sequence and renders other strategies as received", () => {
    expect(timelineOf([step(0, "deploy_new", "running"), step(1, "retire_old", "pending")]).every((i) => i.type === "step")).toBe(true);
    expect(timelineOf([step(0, "shift", "running", { params: { weight: 50 } }), step(1, "shift", "pending", { params: { weight: 100 } })]).every((i) => i.type === "step")).toBe(true);
    const rolling = timelineOf([step(0, "replace", "running", { params: { upto: 25 } }), step(1, "replace", "pending", { params: { upto: 50 } }), step(2, "replace", "pending", { params: { upto: 100 } })]);
    expect(rolling[1]).toMatchObject({ type: "group", label: "Remaining batches", from: 50, to: 100 });
  });
});

describe("rollout panel", () => {
  const view = (extra: Partial<RolloutView> = {}): RolloutView => ({ id: "d1", target: "lambda", status: "running", strategy: "canary", strategy_config: { steps: [{ weight: 10, pause_seconds: 60 }, { weight: 100, pause_seconds: 0 }] }, safety: { bake_seconds: 300 }, steps: active(), ...extra });

  it("feeds the bar from the provider's live split while the step target is still pending", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ traffic: { current_version: "41", new_version: "42", current_percent: 100, new_percent: 0, observed: true } })} canDeploy />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "0");
    const split = screen.getByRole("region", { name: "Traffic split" });
    expect(split).toHaveTextContent(/New version\s*42\s*0%/);
    expect(split).toHaveTextContent(/Current version\s*41\s*100%/);
    expect(split).not.toHaveTextContent("Estimated");
    expect(screen.getByText("10% target")).toBeInTheDocument();
    expect(screen.getByText("5m bake", { exact: false })).toBeInTheDocument();
  });

  it("labels the backend's split as estimated when the provider did not report it", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ traffic: { current_release: "0.1.0", new_release: "0.1.1", current_percent: 90, new_percent: 10, observed: false } })} canDeploy />);
    const split = screen.getByRole("region", { name: "Traffic split" });
    expect(split).toHaveTextContent(/New version\s*0\.1\.1\s*10%/);
    expect(split).toHaveTextContent("Estimated from completed steps");
  });

  it("labels the split as estimated when the backend sends none", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view({ steps: canary(["succeeded", "succeeded", "running"]) })} canDeploy />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "10");
    expect(screen.getByRole("region", { name: "Traffic split" })).toHaveTextContent("Estimated from completed steps");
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
    expect(screen.getByText("15% target")).toBeInTheDocument();
  });

  it("keeps Pause and Abort on a running rollout", () => {
    render(<RolloutPanel projectId="p" appId="a" rollout={view()} canDeploy />);
    expect(screen.getByRole("button", { name: "Pause" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Abort" })).toBeEnabled();
  });
});
