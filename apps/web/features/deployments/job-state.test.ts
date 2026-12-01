import { describe, expect, it } from "vitest";
import type { JobRow } from "@/lib/v1";
import { HISTORY_KINDS, approvalOf, canRedeploy, deploymentHref, elapsed, listedStatus, releaseTag, statusOf, typeOf, versionOf } from "./job-state";

const job = (over: Partial<JobRow>): JobRow => ({ id: "j1", kind: "deploy", status: "done", attempts: 1, created_at: "2026-11-27T03:00:00Z", updated_at: "2026-11-27T03:01:00Z", ...over }) as JobRow;

describe("job state", () => {
  it("reads a failed target as a failed deployment", () => {
    expect(statusOf(job({ result: [{ ok: false, target: "dev", version: "1.2.0" }] })).label).toBe("Failed");
    expect(statusOf(job({ result: [{ ok: true, target: "dev", version: "1.2.0" }] })).label).toBe("Successful");
    expect(statusOf(job({ status: "queued", no_worker: true })).label).toBe("No worker running");
  });

  it("lists a rollout that still waits by its own state, whatever the strategy", () => {
    const done = job({ result: [{ ok: true, target: "test", version: "0.1.2" }] });
    expect(listedStatus(done, { strategy: "recreate", status: "awaiting_approval" }).label).toBe("Awaiting approval");
    expect(listedStatus(done, { strategy: "recreate", status: "paused" }).label).toBe("Paused");
    expect(listedStatus(done, { strategy: "canary", status: "rolled_back" }).label).toBe("Rolled back");
    expect(listedStatus(done, { strategy: "recreate", status: "success" }).label).toBe("Successful");
    expect(listedStatus(done).label).toBe("Successful");
  });

  it("offers Redeploy only for a deploy with a version and the permission", () => {
    expect(versionOf(job({ result: [{ ok: true, target: "dev", version: "1.2.0" }] }))).toBe("1.2.0");
    expect(canRedeploy(job({ version: "1.2.0" }), true)).toBe(true);
    expect(canRedeploy(job({ version: "1.2.0" }), false)).toBe(false);
    expect(canRedeploy(job({ kind: "destroy", version: "1.2.0" }), true)).toBe(false);
    expect(canRedeploy(job({ kind: "destroy_scope", version: "1.2.0" }), true)).toBe(false);
    expect(canRedeploy(job({}), true)).toBe(false);
  });

  it("lists a scope torn down as a tear down", () => {
    expect(HISTORY_KINDS).toBe("deploy,destroy,destroy_scope");
    expect(typeOf(job({ kind: "destroy_scope" }))).toBe("Tear down");
    expect(typeOf(job({ kind: "destroy" }))).toBe("Tear down");
    expect(typeOf(job({}))).toBe("Deploy");
  });

  it("links the page and the release", () => {
    expect(deploymentHref("/projects/p/apps/a", "j 1")).toBe("/projects/p/apps/a/deployments/j%201");
    expect(releaseTag("1.2.0")).toBe("v1.2.0");
    expect(releaseTag("v1.2.0")).toBe("v1.2.0");
    expect(releaseTag("api/v1.2.0")).toBe("api/v1.2.0");
  });
});

describe("elapsed", () => {
  const now = Date.UTC(2026, 10, 27, 3, 5, 0);

  it("reads naive timestamps as UTC and stops at the finish", () => {
    const naive = { created_at: "2026-11-27T03:00:00", started_at: "2026-11-27T03:00:00" };
    expect(elapsed(job({ ...naive, status: "running" }), now)).toBe("5m");
    expect(elapsed(job({ ...naive, finished_at: "2026-11-27T03:01:05" }), now)).toBe("1m 5s");
  });

  it("shows a dash for a job that has not run", () => {
    expect(elapsed(job({ status: "queued" }), now)).toBe("—");
  });

  it("carries the approval a deploy waits for into its page", () => {
    expect(deploymentHref("/projects/p/apps/a", "j1", "r 1")).toBe("/projects/p/apps/a/deployments/j1?approval=r%201");
    expect(deploymentHref("/projects/p/apps/a", "j1")).toBe("/projects/p/apps/a/deployments/j1");
    expect(approvalOf(job({}), "r1")).toBe("r1");
    expect(approvalOf(job({ result: { strategy: "recreate", approval: "r2" } }))).toBe("r2");
    expect(approvalOf(job({ result: [{ ok: true, target: "prod" }] }))).toBeNull();
    expect(approvalOf(job({ result: { approval: "r2" } }), "r9")).toBe("r2");
  });
});
