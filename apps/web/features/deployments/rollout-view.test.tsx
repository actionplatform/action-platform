import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/features/jobs", () => ({
  LiveLog: ({ jobId, live, title }: { jobId: string; live: boolean; title: string }) => <div data-testid="log" data-job={jobId} data-live={String(live)}>{title}</div>,
}));

import { DeploymentControls } from "./deployment-controls";
import { type DeploymentStep, controlsFor, currentWeight } from "./strategies";
import { StepTimeline } from "./step-timeline";
import { RolloutProgress, rolloutProgress } from "./rollout-progress";

afterEach(cleanup);

const step = (position: number, kind: string, status: string, extra: Partial<DeploymentStep> = {}): DeploymentStep => ({ id: `s${position}`, position, kind, status, ...extra });

const steps: DeploymentStep[] = [
  step(0, "deploy_new", "succeeded", { started_at: "2026-11-28T10:00:00Z", finished_at: "2026-11-28T10:00:20Z", params: { weight: 0 } }),
  step(1, "shift", "succeeded", { params: { weight: 5 }, result: { ok: true, detail: "5% routed" } }),
  step(2, "pause", "running", { params: { seconds: 300 } }),
  step(3, "shift", "pending", { params: { weight: 25 } }),
  step(4, "health", "failed", { result: { ok: false, detail: "p95 above budget" } }),
];

describe("StepTimeline", () => {
  it("renders every step with its label and weight", () => {
    render(<StepTimeline steps={steps} />);
    const items = within(screen.getByRole("list", { name: "Deployment steps" })).getAllByRole("listitem");
    expect(items.map((i) => i.getAttribute("data-status"))).toEqual(["succeeded", "group", "cycle", "succeeded", "running", "cycle", "pending", "failed"]);
    expect(screen.getByText("Deploy new version")).toBeInTheDocument();
    expect(screen.getAllByText("5% target")).toHaveLength(2);
    expect(screen.getAllByText("25% target")).toHaveLength(2);
    expect(screen.getByText("20s")).toBeInTheDocument();
    expect(screen.getByText("5m")).toBeInTheDocument();
  });

  it("expands a row to show the result detail", () => {
    render(<StepTimeline steps={steps} />);
    expect(screen.queryByText("p95 above budget")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Health check/ }));
    expect(screen.getByText("p95 above budget")).toBeInTheDocument();
  });

  it("opens the running step on its live log", () => {
    render(<StepTimeline steps={[step(0, "deploy_new", "running", { job_id: "j1" })]} />);
    const log = screen.getByTestId("log");
    expect(log).toHaveAttribute("data-job", "j1");
    expect(log).toHaveAttribute("data-live", "true");
    expect(log).toHaveTextContent("Deploy new version log");
  });

  it("loads a finished step's log only when it is expanded", () => {
    render(<StepTimeline steps={[step(0, "deploy_new", "succeeded", { job_id: "j2" })]} />);
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Deploy new version/ }));
    expect(screen.getByTestId("log")).toHaveAttribute("data-live", "false");
    fireEvent.click(screen.getByRole("button", { name: /Deploy new version/ }));
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
  });

  it("shows no toggle for a step without a job or a result", () => {
    render(<StepTimeline steps={[step(0, "deploy_new", "succeeded")]} />);
    expect(screen.getByText("Deploy new version")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.queryByTestId("log")).not.toBeInTheDocument();
  });

  it("shows the steps a first deploy skipped as skipped, with the reason", () => {
    const reason = "first deploy: no previous version to shift traffic from";
    const skipped = { ok: true, detail: reason, data: { skipped: true, alone: true } };
    render(
      <StepTimeline
        steps={[
          step(0, "deploy_new", "succeeded", { params: { weight: 0 } }),
          step(1, "shift", "skipped", { params: { weight: 5 }, result: skipped }),
          step(2, "pause", "skipped", { params: { seconds: 300 }, result: skipped }),
          step(3, "health", "succeeded"),
          step(4, "shift", "skipped", { params: { weight: 25 }, result: skipped }),
          step(5, "shift", "skipped", { params: { weight: 100 }, result: skipped }),
          step(6, "retire_old", "skipped", { result: skipped }),
        ]}
      />,
    );
    const items = within(screen.getByRole("list", { name: "Deployment steps" })).getAllByRole("listitem");
    expect(items.map((i) => i.getAttribute("data-status"))).toEqual(["succeeded", "group", "cycle", "cycle", "cycle", "skipped"]);
    expect(screen.getAllByText(reason)).toHaveLength(1);
    for (const w of [5, 25, 100]) fireEvent.click(screen.getByRole("button", { name: new RegExp(`^${w}% target`) }));
    expect(screen.getAllByText(reason)).toHaveLength(5);
    expect(screen.queryByText("5m")).not.toBeInTheDocument();
  });

  it("says so when nothing ran yet", () => {
    render(<StepTimeline steps={[]} />);
    expect(screen.getByText("No steps recorded yet.")).toBeInTheDocument();
  });
});

describe("RolloutProgress", () => {
  const five = [step(0, "deploy_new", "succeeded"), step(1, "shift", "skipped"), step(2, "pause", "succeeded"), step(3, "health", "pending"), step(4, "retire_old", "pending")];
  const split = { current_version: "7", new_version: "8", current_release: "1.4.0", new_release: "1.5.0", current_percent: 90, new_percent: 10, observed: true };

  it("counts succeeded and skipped steps and is full only on success", () => {
    expect(rolloutProgress(five, "running")).toBe(60);
    expect(rolloutProgress([], "running")).toBe(0);
    expect(rolloutProgress(five.map((s) => ({ ...s, status: "succeeded" })), "running")).toBe(99);
    expect(rolloutProgress(five, "success")).toBe(100);
  });

  it("shows the progress with the traffic split as text", () => {
    render(<RolloutProgress steps={five} status="running" traffic={split} />);
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "60");
    expect(bar).toHaveAttribute("aria-label", "Rollout 60% complete");
    expect(screen.getByRole("region", { name: "Rollout progress" })).toHaveTextContent(/Traffic: new 10% · current 90%/);
    expect(bar.firstElementChild).toHaveClass("bg-status-warn");
  });

  it("drops the traffic on a first deploy", () => {
    render(<RolloutProgress steps={five} status="running" traffic={{ ...split, current_version: null, current_release: null, current_percent: 0, new_percent: 100, first_deploy: true }} />);
    const region = screen.getByRole("region", { name: "Rollout progress" });
    expect(region).toHaveTextContent(/First deploy ·\s*Rollout\s*1\.5\.0\s*60%/);
    expect(region).not.toHaveTextContent("Traffic:");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-label", "First deploy: Rollout 60% complete");
  });

  it("drops the traffic when the same version is on both sides", () => {
    render(<RolloutProgress steps={five} status="running" traffic={{ ...split, current_release: "1.5.0", current_percent: 0, new_percent: 100 }} />);
    expect(screen.getByRole("region", { name: "Rollout progress" })).not.toHaveTextContent("Traffic:");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "60");
  });

  it("is full and green when the rollout succeeded, red when it failed", () => {
    const { unmount } = render(<RolloutProgress steps={five} status="success" />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByRole("progressbar").firstElementChild).toHaveClass("bg-status-ok");
    unmount();
    render(<RolloutProgress steps={five} status="failure" />);
    expect(screen.getByRole("progressbar").firstElementChild).toHaveClass("bg-status-bad");
  });

  it("follows the steps already shifted", () => {
    expect(currentWeight(steps)).toBe(5);
    expect(currentWeight([step(0, "deploy_new", "succeeded")])).toBe(0);
    expect(currentWeight([step(0, "shift", "succeeded", { params: { weight: 100 } })])).toBe(100);
  });
});

describe("controls per state", () => {
  it("offers only what is valid for the state", () => {
    expect(controlsFor("running", true, steps)).toEqual(["pause", "abort"]);
    expect(controlsFor("running", true, [step(0, "pause", "waiting")])).toEqual(["promote", "pause", "abort"]);
    expect(controlsFor("paused", true)).toEqual(["resume", "abort"]);
    expect(controlsFor("awaiting_approval", true)).toEqual(["promote", "pause", "abort"]);
    for (const s of ["success", "verified", "failure", "rolling_back", "rolled_back", "aborted"]) expect(controlsFor(s, true)).toEqual([]);
  });

  it("offers nothing without the deploy permission", () => {
    expect(controlsFor("running", false)).toEqual([]);
    const { container } = render(<DeploymentControls state="paused" canDeploy={false} onAct={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("renders the buttons of a paused deployment and acts", () => {
    const act = vi.fn();
    render(<DeploymentControls state="paused" canDeploy onAct={act} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent?.trim())).toEqual(["Resume", "Abort"]);
    fireEvent.click(screen.getByRole("button", { name: "Resume" }));
    expect(act).toHaveBeenCalledWith("resume");
  });

  it("confirms before aborting", () => {
    const act = vi.fn();
    render(<DeploymentControls state="running" canDeploy onAct={act} />);
    fireEvent.click(screen.getByRole("button", { name: "Abort" }));
    expect(act).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Abort deployment" }));
    expect(act).toHaveBeenCalledWith("abort");
  });
});
