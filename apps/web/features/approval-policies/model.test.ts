import { describe, expect, it } from "vitest";
import { policyOf, previewOf } from "./fixtures";
import { type RuleDraft, addApprover, approverOptions, changeOf, changedActions, clampRequired, draftOf, expiryText, followers, isDirty, resolutions, resolve, soleText, sourceText } from "./model";

const team = previewOf().team!;
const escalation = previewOf().escalation;
const rule = (over: Partial<RuleDraft> = {}): RuleDraft => ({ enabled: true, required: 1, roles: ["maintainer"], member_ids: [], expires_hours: null, ...over });

describe("resolve, as the API does", () => {
  it("adds the team members holding each role, sorted by name", () => {
    const r = resolve(rule({ roles: ["maintainer", "deployer"] }), team, escalation, true);
    expect(r.approvers).toEqual([
      { user_id: "u2", name: "Ana", rules: ["team_role:deployer"] },
      { user_id: "u1", name: "Fernando", rules: ["team_role:maintainer"] },
    ]);
    expect(r.text).toBe("Resolves to 2 people: Ana, Fernando.");
    expect(r.sole_approver).toBe(false);
    expect(r.warnings).toEqual([]);
  });

  it("warns when nothing is selected", () => {
    const r = resolve(rule({ roles: [] }), team, escalation, true);
    expect(r.warnings.map((w) => w.code)).toEqual(["no_approver"]);
    expect(r.text).toBe("Resolves to nobody: requests for this action stay blocked until they expire.");
  });

  it("warns on a role nobody holds, without escalating", () => {
    const r = resolve(rule({ roles: ["developer"] }), team, escalation, true);
    expect(r.escalated).toBe(false);
    expect(r.warnings).toEqual([{ code: "empty_role", message: "Nobody in the team holds the developer role: it adds no approver.", role: "developer" }]);
  });

  it("takes named members only when they sit in the team above viewer", () => {
    const r = resolve(rule({ roles: [], member_ids: ["u2", "u3", "u7"] }), team, escalation, true);
    expect(r.approvers).toEqual([{ user_id: "u2", name: "Ana", rules: ["member:u2"] }]);
    expect(r.warnings.map((w) => w.code)).toEqual(["not_in_team", "not_in_team"]);
  });

  it("merges a person reached by a role and by name", () => {
    expect(resolve(rule({ member_ids: ["u1"] }), team, escalation, true).approvers).toEqual([{ user_id: "u1", name: "Fernando", rules: ["team_role:maintainer", "member:u1"] }]);
  });

  it("warns when more approvals are needed than people", () => {
    const r = resolve(rule({ required: 3 }), team, escalation, true);
    expect(r.warnings.map((w) => w.code)).toEqual(["required_exceeds"]);
    expect(r.text).toBe("Needs 3 approvals but only 1 person can approve: Fernando.");
  });

  it("escalates a project with no team to the owners and admins", () => {
    const r = resolve(rule(), null, escalation, true);
    expect(r.escalated).toBe(true);
    expect(r.approvers).toEqual([{ user_id: "u9", name: "Olga", rules: ["escalation:org_owners_admins"] }]);
    expect(r.warnings.map((w) => w.code)).toEqual(["escalated"]);
    expect(resolve(rule(), null, [], true).warnings.map((w) => w.code)).toEqual(["escalated", "no_people"]);
  });

  it("marks a sole approver only while the requester may not approve their own", () => {
    expect(resolve(rule(), team, escalation, true).sole_approver).toBe(true);
    expect(resolve(rule(), team, escalation, false).sole_approver).toBe(false);
    expect(soleText(resolve(rule(), team, escalation, true))).toBe("Only Fernando can approve, so they also approve their own requests.");
  });
});

describe("draft", () => {
  it("is clean until something changes, and sends only what changed", () => {
    const saved = draftOf(policyOf());
    const draft = { ...saved, actions: { ...saved.actions, rollback: { ...saved.actions.rollback, enabled: true } } };
    expect(isDirty(saved, saved)).toBe(false);
    expect(isDirty(draft, saved)).toBe(true);
    expect(changedActions(draft, saved)).toEqual(["rollback"]);
    expect(isDirty({ ...saved, rules: { ...saved.rules, email_approvers: false } }, saved)).toBe(true);
    const body = changeOf(draft, saved);
    expect(body.actions).toEqual([{ action: "rollback", enabled: true, required: 1, roles: ["maintainer"], member_ids: [], expires_hours: null }]);
    expect(changeOf({ ...saved, rules: { ...saved.rules, email_approvers: false } }, saved)).toEqual({ rules: { email_approvers: false, no_self_approval: true }, actions: [] });
  });

  it("ignores the order of roles and members", () => {
    const saved = draftOf(policyOf());
    const a = { ...saved, actions: { ...saved.actions, deploy_critical: rule({ roles: ["maintainer", "deployer"] }) } };
    const b = { ...saved, actions: { ...saved.actions, deploy_critical: rule({ roles: ["deployer", "maintainer"] }) } };
    expect(isDirty(a, b)).toBe(false);
  });

  it("keeps approvals between 1 and 3", () => {
    expect([0, 1, 2, 3, 4].map(clampRequired)).toEqual([1, 1, 2, 3, 3]);
  });

  it("adds roles and members once", () => {
    const r = rule();
    expect(addApprover(r, "role:deployer").roles).toEqual(["maintainer", "deployer"]);
    expect(addApprover(r, "role:maintainer")).toBe(r);
    expect(addApprover(r, "role:viewer")).toBe(r);
    expect(addApprover(r, "member:u2").member_ids).toEqual(["u2"]);
    expect(approverOptions(rule({ member_ids: ["u2"] }), [{ user_id: "u1", name: "Fernando" }, { user_id: "u2", name: "Ana" }]).map((o) => o.value)).toEqual(["role:deployer", "role:developer", "member:u1"]);
  });
});

describe("preview of a draft", () => {
  const saved = draftOf(policyOf());

  it("uses the API's answer while the row is unchanged", () => {
    const [only] = resolutions([previewOf({ actions: previewOf().actions.map((a) => ({ ...a, text: "from the API" })) })], "deploy_critical", saved, saved);
    expect(only.resolution.text).toBe("from the API");
  });

  it("recomputes an unsaved row from the team and the escalation the preview returned", () => {
    const draft = { ...saved, actions: { ...saved.actions, deploy_critical: rule({ roles: ["maintainer", "deployer"], required: 2 }) } };
    const [only] = resolutions([previewOf()], "deploy_critical", draft, saved);
    expect(only.resolution.text).toBe("Resolves to 2 people: Ana, Fernando.");
    const [noTeam] = resolutions([previewOf({ team: null })], "deploy_critical", draft, saved);
    expect(noTeam.resolution.escalated).toBe(true);
  });

  it("recomputes every row when the self-approval rule changes", () => {
    const draft = { ...saved, rules: { ...saved.rules, no_self_approval: false } };
    expect(resolutions([previewOf()], "deploy_critical", draft, saved)[0].resolution.sole_approver).toBe(false);
  });

  it("previews the organization's policy on the projects that follow it", () => {
    const items = [previewOf(), previewOf({ project_id: "p2", source: "project" }), previewOf({ project_id: "p3", source: "default" })];
    expect(followers(items, null).map((i) => i.project_id)).toEqual(["p1", "p3"]);
    expect(followers(items, "p2").map((i) => i.project_id)).toEqual(["p2"]);
  });
});

describe("labels", () => {
  it("says where the policy comes from", () => {
    expect(sourceText({ project_id: null, source: "default" }, null)).toBe("Nothing saved yet: no action waits for an approval.");
    expect(sourceText({ project_id: "p1", source: "organization" }, "core")).toBe("core follows the organization's policy. Saving here gives it its own.");
    expect(sourceText({ project_id: "p1", source: "project" }, "core")).toBe("core keeps its own policy, in place of the organization's.");
  });

  it("states how long a request stays open", () => {
    expect(expiryText(rule(), { kind: "deploy", default_expires_hours: 24 })).toBe("A request expires after 1 day (default).");
    expect(expiryText(rule(), { kind: "deploy", default_expires_hours: 48 })).toBe("A request expires after 1 day on a critical or high scope, 2 days otherwise (default).");
    expect(expiryText(rule({ expires_hours: 6 }), { kind: "deploy", default_expires_hours: 48 })).toBe("A request expires after 6 hours.");
    expect(expiryText(rule(), { kind: "team_membership", default_expires_hours: 168 })).toBe("A request expires after 7 days (default).");
  });
});
