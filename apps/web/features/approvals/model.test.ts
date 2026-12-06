import { describe, expect, it } from "vitest";
import { approvalRow, mergeRow, releaseRow, settingsRow, teamRow } from "./fixtures";
import { approvalHref, approverNote, badgeCount, changeOf, decisionGate, diffRows, fromNow, mergeOf, outcomeText, pickApprovalTab, policyText, progressText, releaseOf, requesterOf, ruleLabel, runOutcomeOf, snapshotOf, summaryOf, tabCount, timelineOf, whereOf } from "./model";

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
    expect(outcomeText(releaseRow({ status: "cancelled", reason: "a new commit landed on main" }))).toBe("Cancelled: a new commit landed on main. Nothing runs; ask again.");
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
    expect(snapshotOf({ reason: "checkout is down" }).reason).toBe("checkout is down");
    expect(snapshotOf({}).reason).toBeNull();
  });
});

describe("release request", () => {
  it("reads the versions, the branch, the commit and the dry run", () => {
    expect(releaseOf(releaseRow().snapshot)).toEqual({ branch: "main", sha: "1234567890abcdef", current: "0.71.0", next: "0.72.0", prerelease: false, changelog: "## 0.72.0\n\n- feat: counts", steps: ["Bump LAST_VERSION", "Tag v0.72.0"] });
  });

  it("waits for a dry run that has not finished", () => {
    expect(releaseOf({}).next).toBeNull();
    expect(summaryOf(releaseRow({ snapshot: {} }))).toBeNull();
  });

  it("summarizes the release for the list", () => {
    expect(summaryOf(releaseRow())).toBe("0.71.0 to 0.72.0 from main");
  });
});

describe("merge request", () => {
  it("reads the pull request and what stops it", () => {
    expect(mergeOf(mergeRow().snapshot)).toEqual({ number: 42, url: "https://github.com/acme/stackin-api/pull/42", head: "release/0.72.0", base: "main", sha: "fedcba9876543210", method: "merge", ok: false, problems: ["CI is still running"] });
    expect(summaryOf(mergeRow())).toBe("#42, release/0.72.0 into main");
  });
});

describe("team change request", () => {
  it("shows a role change as before and after", () => {
    const c = changeOf(teamRow().snapshot);
    expect(c.label).toBe("Change a member's team role");
    expect(c.subject).toEqual([{ label: "Member", value: "Ana" }, { label: "Team", value: "platform" }]);
    expect(c.rows).toEqual([{ key: "Team role", before: "developer", after: "maintainer", changed: true }]);
  });

  it("shows a new member with no role before", () => {
    const c = changeOf({ change: "team.add", team: { id: "t1", name: "platform" }, member: { id: "u3", name: "Vera" }, before: null, after: "developer" });
    expect(c.rows).toEqual([{ key: "Team role", before: null, after: "developer", changed: true }]);
  });

  it("names the teams of a project that changes owner", () => {
    const c = changeOf({ change: "project.team", project: { id: "p1", name: "stackin-core" }, before: "t1", after: null, before_name: "platform", after_name: null });
    expect(c.subject).toEqual([{ label: "Project", value: "stackin-core" }]);
    expect(c.rows).toEqual([{ key: "Team", before: "platform", after: "No team", changed: true }]);
  });

  it("lists each repository a settings change turns on", () => {
    const c = changeOf({
      change: "repo_settings.set",
      host: "github",
      org: "acme",
      set: { delete_branch_on_merge: true },
      repos: [
        { repo: "api", before: { delete_branch_on_merge: false }, after: { delete_branch_on_merge: true } },
        { repo: "web", before: { delete_branch_on_merge: null }, after: { delete_branch_on_merge: true } },
      ],
    });
    expect(c.label).toBe("Change repository settings");
    expect(c.subject).toEqual([{ label: "Host", value: "github" }, { label: "Organization", value: "acme" }]);
    expect(c.rows).toEqual([
      { key: "api: delete_branch_on_merge", before: "false", after: "true", changed: true },
      { key: "web: delete_branch_on_merge", before: null, after: "true", changed: true },
    ]);
  });

  it("puts a request on no project under its team", () => {
    expect(whereOf(teamRow())).toEqual({ label: "Team", value: "platform", team: null });
    expect(whereOf(approvalRow())).toEqual({ label: "Project", value: "stackin-core", team: "platform" });
    expect(whereOf(teamRow({ team: null }))).toEqual({ label: "Team", value: "None", team: null });
  });
});

describe("settings change request", () => {
  it("diffs a scope key by key and marks what changes", () => {
    const c = changeOf(settingsRow().snapshot);
    expect(c.subject).toEqual([{ label: "App", value: "stackin-api" }, { label: "Scope", value: "prod" }]);
    expect(c.rows).toEqual([
      { key: "name", before: "prod", after: "prod", changed: false },
      { key: "kind", before: "web", after: "web", changed: false },
      { key: "criticality", before: "high", after: "critical", changed: true },
    ]);
  });

  it("diffs a new deploy target against nothing", () => {
    const c = changeOf({ change: "target.add", app: { id: "a1", name: "web" }, name: "pypi", before: null, after: { kind: "pypi", stages: ["prod", "staging"], observe: false, options: { region: "eu" } } });
    expect(c.subject).toEqual([{ label: "App", value: "web" }, { label: "Deploy target", value: "pypi" }]);
    expect(c.rows).toEqual([
      { key: "kind", before: null, after: "pypi", changed: true },
      { key: "stages", before: null, after: "prod, staging", changed: true },
      { key: "observe", before: null, after: "false", changed: true },
      { key: "options", before: null, after: '{"region":"eu"}', changed: true },
    ]);
  });

  it("reads branch protection as on, off or the organization default", () => {
    const c = changeOf({ change: "protection.set", app: { id: "a1", name: "web" }, name: null, before: null, after: true });
    expect(c.subject).toEqual([{ label: "App", value: "web" }]);
    expect(c.rows).toEqual([{ key: "Enforce", before: "Organization default", after: "On", changed: true }]);
  });

  it("compares plain values when neither side is an object", () => {
    expect(diffRows("a", "b")).toEqual([{ key: "Value", before: "a", after: "b", changed: true }]);
  });
});

describe("run outcome", () => {
  it("is absent before the approved call ran", () => {
    expect(runOutcomeOf("release", releaseRow().snapshot)).toBeNull();
  });

  it("says when it is running, ran or failed", () => {
    expect(runOutcomeOf("release", { outcome: { job: "j1", running: true } })).toMatchObject({ tone: "info", label: "Running", job: "j1" });
    expect(runOutcomeOf("release", { outcome: { job: "j1", ok: true, next: "0.72.0" } })).toMatchObject({ tone: "success", detail: "Released 0.72.0." });
    expect(runOutcomeOf("merge", { outcome: { ok: true, merged: true, merge_sha: "abcdef123456" } })).toMatchObject({ tone: "success", detail: "Merged as abcdef1." });
    expect(runOutcomeOf("team_membership", { outcome: { ok: true, change: "team.role", now: "maintainer" } })).toMatchObject({ tone: "success", detail: "Applied as shown." });
    expect(runOutcomeOf("app_settings", { outcome: { job: "j2", ok: false, error: "scope prod is gone" } })).toMatchObject({ tone: "danger", label: "Failed", detail: "scope prod is gone" });
  });
});

describe("timeline", () => {
  it("is empty without events", () => {
    expect(timelineOf(null)).toEqual([]);
    expect(timelineOf(undefined)).toEqual([]);
  });

  it("names each event and the outcome of the run", () => {
    const rows = timelineOf([
      { kind: "approval.requested", at: "2026-11-30T10:00:00Z", status: "pending" },
      { kind: "approval.decided", at: "2026-11-30T10:05:00Z", status: "approved" },
      { kind: "approval.executed", at: "2026-11-30T10:06:00Z", status: "approved", outcome: "ok", job: "j1", detail: "mock: success" },
      { kind: "approval.executed", at: "2026-11-30T10:07:00Z", status: "approved", outcome: "failed", job: "j2" },
      { kind: "approval.cancelled", at: "2026-11-30T10:08:00Z", status: "expired" },
    ]);
    expect(rows.map((r) => r.label)).toEqual(["Requested", "Approved", "Ran", "Run failed", "Expired"]);
    expect(rows[2]).toMatchObject({ tone: "success", job: "j1", detail: "mock: success" });
    expect(rows[3]).toMatchObject({ tone: "danger", job: "j2" });
  });
});
