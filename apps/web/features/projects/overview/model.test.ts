import { describe, expect, it } from "vitest";
import type { DashboardEvent } from "@/lib/insights";
import type { ApprovalPolicies, FreezeRow } from "@/lib/v1";
import { dependenciesOf } from "../model";
import { ACTIVITY_SHOWN, deployApprovalsOf, freezesReaching, recentActivity, wallClock } from "./model";

const event = (kind: string, at: string | null, title = kind): DashboardEvent => ({ app_id: "a1", app: "api", project_id: "p1", project: "shop", kind, at, title });

describe("recentActivity", () => {
  it("merges the kinds newest first and keeps the limit", () => {
    const out = recentActivity([[event("deployment", "2026-03-01T00:00:00"), event("deployment", "2026-03-04T00:00:00")], [event("release", "2026-03-03T00:00:00")]], 2);
    expect(out.map((e) => `${e.kind}@${e.at}`)).toEqual(["deployment@2026-03-04T00:00:00", "release@2026-03-03T00:00:00"]);
  });

  it("keeps at most three events for the overview", () => {
    const out = recentActivity([[event("deployment", "2026-03-01T00:00:00"), event("deployment", "2026-03-02T00:00:00"), event("deployment", "2026-03-05T00:00:00")], [event("release", "2026-03-03T00:00:00"), event("release", "2026-03-04T00:00:00")]], ACTIVITY_SHOWN);
    expect(ACTIVITY_SHOWN).toBe(3);
    expect(out.map((e) => e.at)).toEqual(["2026-03-05T00:00:00", "2026-03-04T00:00:00", "2026-03-03T00:00:00"]);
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
