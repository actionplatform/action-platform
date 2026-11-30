import { describe, expect, it } from "vitest";
import { policyOf, previewOf } from "./fixtures";
import { type ProjectResolution, type Resolution, type RuleDraft, addApprover, approverOptions, floorOf, ineffectiveText, locks, changeOf, changedActions, clampRequired, draftOf, expiryText, followers, groupResolutions, isDirty, resolutions, resolve, soleText, sourceText } from "./model";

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
    expect(sourceText({ project_id: "p1", source: "project" }, "core")).toBe("core keeps its own policy, which can only make the organization's stricter.");
  });

  it("states how long a request stays open", () => {
    expect(expiryText(rule(), { kind: "deploy", default_expires_hours: 24 })).toBe("A request expires after 1 day (default).");
    expect(expiryText(rule(), { kind: "deploy", default_expires_hours: 48 })).toBe("A request expires after 1 day on a critical or high scope, 2 days otherwise (default).");
    expect(expiryText(rule({ expires_hours: 6 }), { kind: "deploy", default_expires_hours: 48 })).toBe("A request expires after 6 hours.");
    expect(expiryText(rule(), { kind: "team_membership", default_expires_hours: 168 })).toBe("A request expires after 7 days (default).");
  });
});

describe("grouping the projects a rule resolves to", () => {
  const fernando = resolve(rule(), team, escalation, true);
  const at = (projectId: string, resolution: Resolution, projectName = projectId): ProjectResolution => ({ projectId, projectName, resolution });

  it("puts projects that resolve alike in one group, in the order they come", () => {
    const groups = groupResolutions(Array.from({ length: 11 }, (_, i) => at(`p${i}`, fernando, `app-${i}`)));
    expect(groups).toHaveLength(1);
    expect(groups[0].projects.map((p) => p.name)).toEqual(Array.from({ length: 11 }, (_, i) => `app-${i}`));
    expect(groups[0].summary).toBe("11 projects · 1 eligible approver: Fernando");
    expect(groups[0].warn).toBe(false);
  });

  it("splits projects whose approvers differ", () => {
    const both = resolve(rule({ roles: ["maintainer", "deployer"] }), team, escalation, true);
    const groups = groupResolutions([at("a", fernando), at("b", both), at("c", fernando)]);
    expect(groups.map((g) => g.projects.map((p) => p.id))).toEqual([["a", "c"], ["b"]]);
    expect(groups[1].summary).toBe("1 project · 2 eligible approvers: Ana, Fernando");
  });

  it("keeps projects nobody can approve in their own group", () => {
    const nobody = resolve(rule({ roles: ["developer"] }), team, escalation, true);
    const groups = groupResolutions([at("a", fernando), at("b", nobody), at("c", nobody)]);
    expect(groups).toHaveLength(2);
    expect(groups[1]).toMatchObject({ warn: true, summary: "2 projects · No eligible approver · 1 warning" });
    expect(groups[1].problems.map((w) => w.code)).toEqual(["empty_role"]);
  });

  it("splits the same people under different conditions", () => {
    const short = resolve(rule({ required: 2 }), team, escalation, true);
    const free = resolve(rule(), team, escalation, false);
    const escalated = resolve(rule(), null, [{ user_id: "u1", name: "Fernando", role: "owner" }], true);
    const groups = groupResolutions([at("a", fernando), at("b", short), at("c", free), at("d", escalated)]);
    expect(groups).toHaveLength(4);
    expect(groups.map((g) => g.summary)).toEqual([
      "1 project · 1 eligible approver: Fernando",
      "1 project · 1 eligible approver: Fernando · 1 warning",
      "1 project · 1 eligible approver: Fernando",
      "1 project · 1 eligible approver: Fernando · escalated to owners and admins",
    ]);
    expect(groups[1].warn).toBe(true);
  });

  it("pluralizes projects, approvers and warnings", () => {
    const two = resolve(rule({ roles: ["maintainer", "deployer"], required: 3, member_ids: ["u7", "u8"] }), team, escalation, true);
    const [g] = groupResolutions([at("a", two), at("b", two)]);
    expect(g.summary).toBe("2 projects · 2 eligible approvers: Ana, Fernando · 3 warnings");
    expect(groupResolutions([at("a", fernando)])[0].summary).toBe("1 project · 1 eligible approver: Fernando");
  });

  it("states the self-approval exception once per group, only where it applies", () => {
    const free = resolve(rule(), team, escalation, false);
    const groups = groupResolutions([at("a", fernando), at("b", fernando), at("c", free)]);
    expect(groups[0].sole).toBe("Only Fernando can approve, so they also approve their own requests.");
    expect(groups[1].sole).toBeNull();
    const escalated = resolve(rule(), null, [{ user_id: "u9", name: "Olga", role: "owner" }], true);
    expect(groupResolutions([at("d", escalated)])[0].sole).toBeNull();
  });
});

describe("an override over the organization's policy", () => {
  const floor = { action: "release" as const, enabled: true, required: 2, roles: ["maintainer" as const, "deployer" as const], member_ids: [], expires_hours: 12 };
  const policy = policyOf({ project_id: "p1", organization: { rules: { email_approvers: true, no_self_approval: false }, actions: [floor] } });

  it("finds the organization's row and locks what would relax it", () => {
    expect(floorOf(policy, "release")).toEqual(floor);
    expect(floorOf(policy, "merge")).toBeNull();
    expect(floorOf(policyOf(), "release")).toBeNull();
    expect(locks(floorOf(policy, "release"))).toEqual({ enabled: true, minRequired: 2 });
    expect(locks(null)).toEqual({ enabled: false, minRequired: 1 });
  });

  it("offers only the approvers the organization's row resolves to", () => {
    const options = approverOptions(rule({ roles: [] }), [{ user_id: "u1", name: "Fernando" }, { user_id: "u2", name: "Ana" }, { user_id: "u5", name: "Dora" }], floor, team);
    expect(options.map((o) => o.value)).toEqual(["role:maintainer", "role:deployer", "member:u1", "member:u2"]);
  });

  it("resolves to the approvers both rows reach and warns about the rest", () => {
    const r = resolve(rule({ roles: ["maintainer"], member_ids: ["u2"] }), team, escalation, true, { ...floor, roles: ["maintainer"] });
    expect(r.approvers.map((a) => a.user_id)).toEqual(["u1"]);
    expect(r.warnings.map((w) => w.code)).toContain("outside_organization");
  });

  it("names the saved fields the organization's policy overrides", () => {
    expect(ineffectiveText([])).toBeNull();
    expect(ineffectiveText(["release.enabled", "rules.no_self_approval"])).toBe("Set by the organization policy, so not applied here: release.enabled, rules.no_self_approval.");
  });
});
