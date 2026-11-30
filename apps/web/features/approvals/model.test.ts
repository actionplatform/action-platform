import { describe, expect, it } from "vitest";
import { approvalRow } from "./fixtures";
import { approvalHref, approverNote, badgeCount, decisionGate, fromNow, outcomeText, pickApprovalTab, policyText, progressText, requesterOf, ruleLabel, snapshotOf, tabCount } from "./model";

describe("approval counts", () => {
  const counts = { pending: 4, history: 9, to_decide: 2 };

  it("counts each tab from the list's counts", () => {
    expect(tabCount(counts, "pending")).toBe(4);
    expect(tabCount(counts, "history")).toBe(9);
  });

  it("badges only what waits for the caller", () => {
    expect(badgeCount(counts)).toBe(2);
    expect(badgeCount(null)).toBe(0);
    expect(badgeCount({ to_decide: -1 })).toBe(0);
  });

  it("falls back to Pending for an unknown tab", () => {
    expect(pickApprovalTab("history")).toBe("history");
    expect(pickApprovalTab(["history", "pending"])).toBe("history");
    expect(pickApprovalTab("other")).toBe("pending");
    expect(pickApprovalTab(undefined)).toBe("pending");
  });

  it("links a request to the route the e-mails point at", () => {
    expect(approvalHref("r 1")).toBe("/approvals/r%201");
  });
});

describe("decision gate", () => {
  it("offers the buttons only to someone who may decide a pending request", () => {
    expect(decisionGate(approvalRow())).toEqual({ show: true });
  });

  it("explains why the caller cannot decide", () => {
    expect(decisionGate(approvalRow({ can_decide: false, why_not: "the requester cannot approve their own request while another approver exists" }))).toEqual({
      show: false,
      reason: "The requester cannot approve their own request while another approver exists.",
    });
    expect(decisionGate(approvalRow({ can_decide: false, why_not: null }))).toEqual({ show: false, reason: "You cannot decide this request." });
  });

  it("never offers a decided request, whatever can_decide says", () => {
    const gate = decisionGate(approvalRow({ status: "approved", can_decide: true }));
    expect(gate.show).toBe(false);
  });
});

describe("request text", () => {
  it("names an agent session after the person who owns it", () => {
    expect(requesterOf(approvalRow({ agent: true, requested_via: "Claude Code" }))).toBe("Ana through Claude Code");
    expect(requesterOf(approvalRow())).toBe("Ana");
    expect(requesterOf(approvalRow({ requested_by: null }))).toBe("Someone");
  });

  it("reads the rules that made someone an approver", () => {
    expect(ruleLabel("team_role:maintainer")).toBe("Maintainer");
    expect(ruleLabel("member:u1")).toBe("Named approver");
    expect(ruleLabel("escalation:org_owners_admins")).toBe("Owner or admin");
  });

  it("says why the requester is not eligible", () => {
    const [bruno, ana] = approvalRow().approvers;
    expect(approverNote(bruno, "u2")).toBeNull();
    expect(approverNote(ana, "u2")).toMatch(/cannot approve their own request/);
  });

  it("counts approvals against what is required", () => {
    expect(progressText(approvalRow({ approvals: 1, required: 2 }))).toBe("1 of 2 approvals");
    expect(progressText(approvalRow())).toBe("0 of 1 approval");
  });

  it("states the outcome of a decided request", () => {
    expect(outcomeText(approvalRow())).toBeNull();
    expect(outcomeText(approvalRow({ status: "approved", decisions: [{ user_id: "u1", name: "Bruno", decision: "approved", note: null, via: "web", at: "2026-11-30T11:00:00Z" }] }))).toBe("Approved by Bruno. What was shown runs now.");
    expect(outcomeText(approvalRow({ status: "cancelled", reason: "a new release was cut: v0.72.0" }))).toBe("Cancelled: a new release was cut: v0.72.0. Nothing runs; ask again to deploy.");
  });

  it("describes the policy the request opened with", () => {
    expect(policyText({ source: "project", held_by_freeze: true })).toBe("The project's own policy, held by a freeze");
    expect(policyText({ source: "organization", escalated: true })).toBe("The organization's policy, escalated to the organization's owners and admins");
  });

  it("reads past and future times", () => {
    const now = Date.parse("2026-11-30T12:00:00Z");
    expect(fromNow("2026-11-30T11:50:00Z", now)).toBe("10 min ago");
    expect(fromNow("2026-11-30T15:00:00Z", now)).toBe("in 3 hours");
    expect(fromNow("2026-12-05T12:00:00Z", now)).toBe("in 5 days");
  });
});

describe("snapshot", () => {
  it("reads the release, the readiness and the dry run shown to the approvers", () => {
    const snap = snapshotOf(approvalRow().snapshot);
    expect(snap.tag).toBe("v0.71.0");
    expect(snap.liveVersion).toBe("0.70.3");
    expect(snap.readiness?.verdict).toBe("ok");
    expect(snap.readiness?.checks.map((c) => [c.id, c.ok, c.severity])).toEqual([["ci.green", true, "error"], ["db.migrations", false, "warning"]]);
    expect(snap.dryRun).toEqual([{ target: "prod-lambda", ok: true, version: "0.71.0", error: null, url: null }]);
  });

  it("takes a dry run that failed as a single answer", () => {
    expect(snapshotOf({ dry_run: { ok: false, error: "no credentials" } }).dryRun).toEqual([{ target: "target", ok: false, version: null, error: "no credentials", url: null }]);
  });

  it("copes with a request that has not opened yet", () => {
    expect(snapshotOf({ dry_run: null })).toMatchObject({ tag: null, readiness: null, dryRun: null });
    expect(snapshotOf(null).dryRun).toBeNull();
  });
});
