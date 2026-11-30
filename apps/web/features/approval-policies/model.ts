import type { ApprovalActionPreview, ApprovalPolicies, ApprovalPoliciesChange, ApprovalPreviewPerson, ApprovalPreviewTeam, ApprovalPreviewWarning, ApprovalProjectPreview } from "@/lib/v1";

export const APPROVER_ROLES = ["maintainer", "deployer", "developer"] as const;
export type ApproverRole = (typeof APPROVER_ROLES)[number];
export const MIN_REQUIRED = 1;
export const MAX_REQUIRED = 3;

export const ROLE_LABELS: Record<ApproverRole, string> = { maintainer: "Maintainers", deployer: "Deployers", developer: "Developers" };

export type ActionId = ApprovalPolicies["actions"][number]["action"];
export type RuleDraft = { enabled: boolean; required: number; roles: ApproverRole[]; member_ids: string[]; expires_hours: number | null };
export type Rules = ApprovalPolicies["rules"];
export type Draft = { rules: Rules; actions: Record<string, RuleDraft> };

export type Approver = { user_id: string; name: string; rules: string[] };
export type Floor = NonNullable<ApprovalPolicies["organization"]>["actions"][number];

export const LOCKED_HINT = "Set by the organization policy";

export function floorOf(policy: Pick<ApprovalPolicies, "organization">, action: string): Floor | null {
  return policy.organization?.actions.find((a) => a.action === action && a.enabled) ?? null;
}

export function locks(floor: Floor | null): { enabled: boolean; minRequired: number } {
  return { enabled: floor !== null, minRequired: floor?.required ?? MIN_REQUIRED };
}

export function ineffectiveText(fields: string[]): string | null {
  return fields.length ? `${LOCKED_HINT}, so not applied here: ${fields.join(", ")}.` : null;
}
export type Resolution = { approvers: Approver[]; count: number; escalated: boolean; sole_approver: boolean; text: string; warnings: ApprovalPreviewWarning[] };

export function isRole(value: string): value is ApproverRole {
  return (APPROVER_ROLES as readonly string[]).includes(value);
}

export function draftOf(policy: Pick<ApprovalPolicies, "rules" | "actions">): Draft {
  return {
    rules: { ...policy.rules },
    actions: Object.fromEntries(policy.actions.map((a) => [a.action, { enabled: a.enabled, required: a.required, roles: a.roles.filter(isRole), member_ids: [...a.member_ids], expires_hours: a.expires_hours }])),
  };
}

function sameRule(a: RuleDraft, b: RuleDraft | undefined): boolean {
  if (!b) return false;
  return a.enabled === b.enabled && a.required === b.required && a.expires_hours === b.expires_hours && [...a.roles].sort().join() === [...b.roles].sort().join() && [...a.member_ids].sort().join() === [...b.member_ids].sort().join();
}

export function changedActions(draft: Draft, saved: Draft): string[] {
  return Object.keys(draft.actions).filter((id) => !sameRule(draft.actions[id], saved.actions[id]));
}

export function rulesChanged(draft: Draft, saved: Draft): boolean {
  return draft.rules.email_approvers !== saved.rules.email_approvers || draft.rules.no_self_approval !== saved.rules.no_self_approval;
}

export function isDirty(draft: Draft, saved: Draft): boolean {
  return rulesChanged(draft, saved) || changedActions(draft, saved).length > 0;
}

export function changeOf(draft: Draft, saved: Draft): ApprovalPoliciesChange {
  const changed = new Set(changedActions(draft, saved));
  return {
    rules: { ...draft.rules },
    actions: Object.entries(draft.actions).filter(([action]) => changed.has(action)).map(([action, r]) => ({ action: action as ActionId, enabled: r.enabled, required: clampRequired(r.required), roles: r.roles, member_ids: r.member_ids, expires_hours: r.expires_hours })),
  };
}

export function clampRequired(n: number): number {
  return Math.min(MAX_REQUIRED, Math.max(MIN_REQUIRED, Math.round(n)));
}

function byName(a: { name: string; user_id: string }, b: { name: string; user_id: string }): number {
  const x = a.name.toLowerCase();
  const y = b.name.toLowerCase();
  if (x !== y) return x < y ? -1 : 1;
  return a.user_id < b.user_id ? -1 : a.user_id > b.user_id ? 1 : 0;
}

function plural(count: number): string {
  return count === 1 ? "person" : "people";
}

export function resolutionText(approvers: Approver[], escalated: boolean, required: number): string {
  const names = approvers.map((a) => a.name).join(", ");
  const count = approvers.length;
  if (escalated) return `No team owns this project: escalates to the organization's owners and admins (${count} ${plural(count)}): ${names}.`;
  if (!count) return "Resolves to nobody: requests for this action stay blocked until they expire.";
  if (count < required) return `Needs ${required} approvals but only ${count} ${plural(count)} can approve: ${names}.`;
  return `Resolves to ${count} ${plural(count)}: ${names}.`;
}

function short(required: number, count: number): ApprovalPreviewWarning[] {
  return count && required > count ? [{ code: "required_exceeds", message: `Needs ${required} approvals but only ${count} can approve.`, role: null }] : [];
}

export function resolve(rule: RuleDraft, team: ApprovalPreviewTeam | null, escalation: ApprovalPreviewPerson[], noSelfApproval: boolean, within: Floor | null = null): Resolution {
  if (within && team) {
    const own = resolve(rule, team, escalation, noSelfApproval);
    const allowed = new Set(resolve({ ...within, roles: within.roles.filter(isRole), enabled: true }, team, escalation, noSelfApproval).approvers.map((a) => a.user_id));
    const kept = own.approvers.filter((a) => allowed.has(a.user_id));
    const warnings = own.warnings.filter((w) => w.code !== "required_exceeds");
    if (kept.length < own.approvers.length) warnings.push({ code: "outside_organization", message: "An approver the project names is not one the organization's policy resolves to: they add no approver.", role: null });
    return finish(kept, false, [...warnings, ...short(rule.required, kept.length)], rule.required, noSelfApproval);
  }

  if (!team) {
    const approvers = escalation.map((p) => ({ user_id: p.user_id, name: p.name, rules: ["escalation:org_owners_admins"] }));
    const warnings: ApprovalPreviewWarning[] = [{ code: "escalated", message: "No team owns this project: its requests go to the organization's owners and admins.", role: null }];
    if (!approvers.length) warnings.push({ code: "no_people", message: "The organization has no owner or admin to escalate to.", role: null });
    return finish(approvers, true, [...warnings, ...short(rule.required, approvers.length)], rule.required, noSelfApproval);
  }

  const warnings: ApprovalPreviewWarning[] = [];
  const found = new Map<string, Approver>();
  const roles = rule.roles.filter(isRole);

  if (!roles.length && !rule.member_ids.length) warnings.push({ code: "no_approver", message: "No approver selected: requests for this action could never be approved.", role: null });

  for (const role of roles) {
    const holders = team.members.filter((p) => p.role === role);
    if (!holders.length) warnings.push({ code: "empty_role", message: `Nobody in the team holds the ${role} role: it adds no approver.`, role });
    for (const p of holders) {
      const seen = found.get(p.user_id) ?? { user_id: p.user_id, name: p.name, rules: [] };
      seen.rules.push(`team_role:${role}`);
      found.set(p.user_id, seen);
    }
  }

  const seated = new Map(team.members.filter((p) => isRole(p.role)).map((p) => [p.user_id, p]));
  for (const id of rule.member_ids) {
    const seat = seated.get(id);
    if (!seat) {
      warnings.push({ code: "not_in_team", message: "A member chosen as approver is not in the project's team, or only as viewer: they add no approver.", role: null });
      continue;
    }
    const seen = found.get(id) ?? { user_id: id, name: seat.name, rules: [] };
    seen.rules.push(`member:${id}`);
    found.set(id, seen);
  }

  const approvers = [...found.values()].sort(byName);
  return finish(approvers, false, [...warnings, ...short(rule.required, approvers.length)], rule.required, noSelfApproval);
}

function finish(approvers: Approver[], escalated: boolean, warnings: ApprovalPreviewWarning[], required: number, noSelfApproval: boolean): Resolution {
  return { approvers, count: approvers.length, escalated, sole_approver: approvers.length === 1 && noSelfApproval, text: resolutionText(approvers, escalated, required), warnings };
}

function fromServer(row: ApprovalActionPreview): Resolution {
  return { approvers: row.approvers, count: row.count, escalated: row.escalated, sole_approver: row.sole_approver, text: row.text, warnings: row.warnings };
}

export type ProjectResolution = { projectId: string; projectName: string; resolution: Resolution };

export function followers(items: ApprovalProjectPreview[], project: string | null): ApprovalProjectPreview[] {
  return project ? items.filter((i) => i.project_id === project) : items.filter((i) => i.source !== "project");
}

export function resolutions(items: ApprovalProjectPreview[], action: string, draft: Draft, saved: Draft, within: Floor | null = null): ProjectResolution[] {
  const recompute = rulesChanged(draft, saved) || !sameRule(draft.actions[action], saved.actions[action]);
  return items.map((item) => {
    const server = item.actions.find((a) => a.action === action);
    const resolution = !recompute && server ? fromServer(server) : resolve(draft.actions[action], item.team ?? null, item.escalation, draft.rules.no_self_approval, within);
    return { projectId: item.project_id, projectName: item.project_name, resolution };
  });
}

export function soleText(resolution: Resolution): string | null {
  if (!resolution.sole_approver || resolution.escalated) return null;
  return `Only ${resolution.approvers[0]?.name ?? "one person"} can approve, so they also approve their own requests.`;
}

export type ResolutionGroup = {
  projects: { id: string; name: string }[];
  resolution: Resolution;
  summary: string;
  warn: boolean;
  problems: ApprovalPreviewWarning[];
  sole: string | null;
};

function counted(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

function groupKey(r: Resolution): string {
  const ids = r.approvers.map((a) => a.user_id).sort();
  const warnings = r.warnings.map((w) => JSON.stringify([w.code, w.role ?? null, w.message])).sort();
  return JSON.stringify([ids, r.count, r.escalated, r.sole_approver, warnings]);
}

export function groupSummary(projects: number, r: Resolution): string {
  const who = r.count ? `${counted(r.count, "eligible approver", "eligible approvers")}: ${r.approvers.map((a) => a.name).join(", ")}` : "No eligible approver";
  const notes = r.warnings.filter((w) => w.code !== "escalated").length;
  return [counted(projects, "project", "projects"), who, r.escalated ? "escalated to owners and admins" : null, notes ? counted(notes, "warning", "warnings") : null].filter(Boolean).join(" · ");
}

export function groupResolutions(resolved: ProjectResolution[]): ResolutionGroup[] {
  const groups = new Map<string, { projects: { id: string; name: string }[]; resolution: Resolution }>();
  for (const { projectId, projectName, resolution } of resolved) {
    const key = groupKey(resolution);
    const group = groups.get(key) ?? { projects: [], resolution };
    group.projects.push({ id: projectId, name: projectName });
    groups.set(key, group);
  }
  return [...groups.values()].map(({ projects, resolution }) => {
    const problems = resolution.warnings.filter((w) => w.code !== "escalated" && w.code !== "required_exceeds");
    return {
      projects,
      resolution,
      summary: groupSummary(projects.length, resolution),
      warn: resolution.count === 0 || problems.length > 0 || resolution.warnings.some((w) => w.code === "required_exceeds"),
      problems,
      sole: soleText(resolution),
    };
  });
}

export type ApproverOption ={ value: string; label: string; hint: string };

export function approverOptions(rule: RuleDraft, people: { user_id: string; name: string }[], floor: Floor | null = null, team: ApprovalPreviewTeam | null = null): ApproverOption[] {
  const allowedRole = (r: string) => !floor || (floor.roles as string[]).includes(r);
  const seats = new Map((team?.members ?? []).map((m) => [m.user_id, m.role]));
  const allowedMember = (id: string) => !floor || floor.member_ids.includes(id) || allowedRole(seats.get(id) ?? "");
  const roles = APPROVER_ROLES.filter((r) => !rule.roles.includes(r) && allowedRole(r)).map((r) => ({ value: `role:${r}`, label: ROLE_LABELS[r], hint: "Team role" }));
  const members = people.filter((p) => !rule.member_ids.includes(p.user_id) && allowedMember(p.user_id)).map((p) => ({ value: `member:${p.user_id}`, label: p.name, hint: "Member" }));
  return [...roles, ...members];
}

export function addApprover(rule: RuleDraft, value: string): RuleDraft {
  if (value.startsWith("role:")) {
    const role = value.slice(5);
    return isRole(role) && !rule.roles.includes(role) ? { ...rule, roles: [...rule.roles, role] } : rule;
  }
  if (value.startsWith("member:")) {
    const id = value.slice(7);
    return id && !rule.member_ids.includes(id) ? { ...rule, member_ids: [...rule.member_ids, id] } : rule;
  }
  return rule;
}

export function sourceText(policy: Pick<ApprovalPolicies, "project_id" | "source">, projectName: string | null): string {
  if (!policy.project_id) return policy.source === "default" ? "Nothing saved yet: no action waits for an approval." : "Every project without its own policy follows this one.";
  if (policy.source === "project") return `${projectName ?? "This project"} keeps its own policy, which can only make the organization's stricter.`;
  return `${projectName ?? "This project"} follows the organization's policy. Saving here gives it its own.`;
}

function span(hours: number): string {
  return hours % 24 === 0 ? `${hours / 24} day${hours === 24 ? "" : "s"}` : `${hours} hour${hours === 1 ? "" : "s"}`;
}

export function expiryText(rule: RuleDraft, action: { kind: string; default_expires_hours: number }): string {
  if (rule.expires_hours !== null) return `A request expires after ${span(rule.expires_hours)}.`;
  const base = action.default_expires_hours;
  if ((action.kind === "deploy" || action.kind === "rollback") && base > 24) return `A request expires after 1 day on a critical or high scope, ${span(base)} otherwise (default).`;
  return `A request expires after ${span(base)} (default).`;
}
