import { describe, expect, it } from "vitest";
import { runSignature, runsSignature } from "./poll";
import type { RolloutView } from "./rollout-panel";

const rollout = (status: string, steps: string[], traffic: RolloutView["traffic"] = null): RolloutView => ({ id: "d1", target: "t", status, strategy: "canary", steps: steps.map((s, i) => ({ id: `s${i}`, position: i, kind: "shift", status: s })), traffic });

describe("runSignature", () => {
  it("is stable while nothing changes", () => {
    expect(runSignature({ jobStatus: "running", rollouts: [rollout("running", ["running", "pending"])] })).toBe(runSignature({ jobStatus: "running", rollouts: [rollout("running", ["running", "pending"])] }));
  });

  it("changes when the job, a rollout or a step moves", () => {
    const base = runSignature({ jobStatus: "running", rollouts: [rollout("running", ["running"])] });
    expect(runSignature({ jobStatus: "done", rollouts: [rollout("running", ["running"])] })).not.toBe(base);
    expect(runSignature({ jobStatus: "running", rollouts: [rollout("paused", ["running"])] })).not.toBe(base);
    expect(runSignature({ jobStatus: "running", rollouts: [rollout("running", ["succeeded"])] })).not.toBe(base);
  });
});

describe("runsSignature", () => {
  it("changes when a job or its rollout changes state", () => {
    const jobs = [{ id: "j1", status: "running" }];
    const base = runsSignature({ jobs, rollouts: { j1: { strategy: "canary", status: "running" } } });
    expect(runsSignature({ jobs, rollouts: { j1: { strategy: "canary", status: "paused" } } })).not.toBe(base);
    expect(runsSignature({ jobs: [{ id: "j1", status: "done" }], rollouts: {} })).not.toBe(base);
  });
});
