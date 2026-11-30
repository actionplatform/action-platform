import { describe, expect, it } from "vitest";
import type { DashboardEvent } from "@/lib/insights";
import type { ApprovalPolicies, DeploymentRow, FreezeRow } from "@/lib/v1";
import { dependenciesOf } from "../model";
import { deployApprovalsOf, environmentsOf, freezesReaching, recentActivity, wallClock } from "./model";

const scope = (name: string, criticality = "high") => ({ id: name, name, kind: "web", criticality, created_at: "2026-01-01T00:00:00Z" });

const deployment = (over: Partial<DeploymentRow>): DeploymentRow => ({ id: "d", target: "aws", kind: "lambda", stage: "prod", version: "1.0.0", status: "verified", executor: "platform", synced_at: "2026-01-01T00:00:00Z", strategy: "recreate", ...over }) as DeploymentRow;

const event = (kind: string, at: string | null, title = kind): DashboardEvent => ({ app_id: "a1", app: "api", project_id: "p1", project: "shop", kind, at, title });

describe("environmentsOf", () => {
  it("takes the running version from the latest shipped deployment, not a newer failure", () => {
    const [prod] = environmentsOf([scope("prod")], [
      deployment({ id: "1", version: "1.2.0", status: "failure", job_id: "j3", finished_at: "2026-03-03T00:00:00Z" }),
      deployment({ id: "2", version: "1.1.0", status: "verified", job_id: "j2", finished_at: "2026-03-02T00:00:00Z" }),
      deployment({ id: "3", version: "1.0.0", status: "verified", job_id: "j1", finished_at: "2026-03-01T00:00:00Z" }),
    ]);
    expect(prod.running).toEqual([{ target: "aws", version: "1.1.0", at: "2026-03-02T00:00:00Z" }]);
    expect(prod.last).toEqual({ target: "aws", version: "1.2.0", status: "failure", at: "2026-03-03T00:00:00Z", jobId: "j3" });
  });

  it("orders by time whatever order the rows come in", () => {
    const [prod] = environmentsOf([scope("prod")], [
      deployment({ id: "old", version: "1.0.0", finished_at: "2026-03-01T00:00:00Z" }),
      deployment({ id: "new", version: "2.0.0", finished_at: "2026-03-05T00:00:00Z" }),
    ]);
    expect(prod.running[0].version).toBe("2.0.0");
  });

  it("keeps one running version per target", () => {
    const [prod] = environmentsOf([scope("prod")], [
      deployment({ target: "eu", version: "2.0.0", finished_at: "2026-03-02T00:00:00Z" }),
      deployment({ target: "us", version: "1.9.0", finished_at: "2026-03-01T00:00:00Z" }),
      deployment({ target: "eu", version: "1.8.0", finished_at: "2026-02-01T00:00:00Z" }),
    ]);
    expect(prod.running.map((r) => `${r.target}@${r.version}`)).toEqual(["eu@2.0.0", "us@1.9.0"]);
  });

  it("leaves a scope without deployments empty and ignores other stages", () => {
    const [staging] = environmentsOf([scope("staging", "test")], [deployment({ stage: "prod" }), deployment({ stage: null })]);
    expect(staging).toEqual({ name: "staging", kind: "web", criticality: "test", running: [], last: null });
  });

  it("returns nothing when no scope is registered", () => {
    expect(environmentsOf([], [deployment({})])).toEqual([]);
  });
});

describe("recentActivity", () => {
  it("merges the kinds newest first and keeps the limit", () => {
    const out = recentActivity([[event("deployment", "2026-03-01T00:00:00"), event("deployment", "2026-03-04T00:00:00")], [event("release", "2026-03-03T00:00:00")]], 2);
    expect(out.map((e) => `${e.kind}@${e.at}`)).toEqual(["deployment@2026-03-04T00:00:00", "release@2026-03-03T00:00:00"]);
  });

  it("is empty when every source is empty", () => {
    expect(recentActivity([[], []], 8)).toEqual([]);
  });
});

describe("deployApprovalsOf", () => {
  const policy = (actions: Partial<ApprovalPolicies["actions"][number]>[]) => ({ actions: actions.map((a) => ({ kind: "deploy", enabled: true, required: 1, label: "x", ...a })) }) as ApprovalPolicies;

  it("lists only the enabled deploy actions", () => {
    expect(deployApprovalsOf(policy([{ label: "Deploy to critical scopes", required: 2 }, { label: "Deploy to test scopes", enabled: false }, { kind: "release", label: "Release" }]))).toEqual([{ label: "Deploy to critical scopes", required: 2 }]);
  });

  it("is empty when no deploy waits for approval", () => {
    expect(deployApprovalsOf(policy([]))).toEqual([]);
  });
});

describe("freezesReaching", () => {
  const freeze = (over: Partial<FreezeRow>): FreezeRow => ({ id: "f", name: "f", starts_at: "2026-12-20T00:00", ends_at: "2026-12-27T00:00", repeat: "none", criticalities: ["critical"], app_ids: [], project_id: null, enabled: true, can_edit: false, created_at: "", updated_at: "", ...over });

  it("keeps organization-wide, project and app freezes that reach the app", () => {
    const rows = [freeze({ id: "org" }), freeze({ id: "project", project_id: "p1" }), freeze({ id: "app", project_id: "p1", app_ids: ["a1"] })];
    expect(freezesReaching(rows, "p1", "a1", "2026-12-01T00:00").map((f) => f.id)).toEqual(["org", "project", "app"]);
  });

  it("drops disabled freezes, other projects and other apps", () => {
    const rows = [freeze({ id: "off", enabled: false }), freeze({ id: "other", project_id: "p2" }), freeze({ id: "sibling", project_id: "p1", app_ids: ["a2"] })];
    expect(freezesReaching(rows, "p1", "a1", "2026-12-01T00:00")).toEqual([]);
  });

  it("drops one-off freezes that already ended and keeps weekly ones", () => {
    const rows = [freeze({ id: "past", ends_at: "2026-11-01T00:00" }), freeze({ id: "weekly", repeat: "weekly", ends_at: "2026-01-05T08:00" }), freeze({ id: "next", ends_at: "2026-12-27T00:00" })];
    expect(freezesReaching(rows, "p1", "a1", "2026-12-01T00:00").map((f) => f.id)).toEqual(["weekly", "next"]);
  });

  it("reads the wall clock in the organization's zone", () => {
    expect(wallClock(new Date("2026-12-01T02:30:00Z"), "America/Sao_Paulo")).toBe("2026-11-30T23:30");
  });
});

describe("dependenciesOf", () => {
  it("reads each service with its provider", () => {
    expect(dependenciesOf({ db: "aws-rds", cache: "", queue: { provider: "x" } })).toEqual([{ name: "db", provider: "aws-rds" }, { name: "cache", provider: null }, { name: "queue", provider: null }]);
  });
});
