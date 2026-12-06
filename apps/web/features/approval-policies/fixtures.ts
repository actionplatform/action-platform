import type { ApprovalPolicies, ApprovalPolicyAction, ApprovalProjectPreview } from "@/lib/v1";

const CATALOG: [ApprovalPolicyAction["action"], ApprovalPolicyAction["kind"], string, boolean, number][] = [
  ["deploy_critical", "deploy", "Deploy to critical scopes", true, 24],
  ["deploy_high_medium", "deploy", "Deploy to high and medium scopes", true, 48],
  ["deploy_test_low", "deploy", "Deploy to test and low scopes", true, 48],
  ["rollback", "rollback", "Rollback", true, 48],
  ["release", "release", "Release", true, 48],
  ["merge", "merge", "Merge to the default branch", true, 48],
  ["team_membership", "team_membership", "Team membership changes", true, 168],
  ["app_settings", "app_settings", "App settings changes", true, 168],
  ["repo_settings", "repo_settings", "Repository settings changes", true, 168],
];

export function policyOf(over: Partial<ApprovalPolicies> = {}, enabled: string[] = ["deploy_critical"]): ApprovalPolicies {
  return {
    project_id: null,
    source: "organization",
    overridden: false,
    rules: { email_approvers: true, no_self_approval: true },
    actions: CATALOG.map(([action, kind, label, enforced, hours]) => ({ action, kind, label, hint: `${label} hint`, enforced, enabled: enabled.includes(action), required: 1, roles: ["maintainer"], member_ids: [], expires_hours: null, default_expires_hours: hours })),
    updated_at: "2026-11-30T09:00:00Z",
    updated_by: "Fernando",
    can_edit: true,
    organization: null,
    ineffective: [],
    ...over,
  };
}

export function previewOf(over: Partial<ApprovalProjectPreview> = {}): ApprovalProjectPreview {
  return {
    project_id: "p1",
    project_name: "stackin-core",
    source: "organization",
    team: {
      id: "t1",
      name: "platform",
      members: [
        { user_id: "u1", name: "Fernando", role: "maintainer" },
        { user_id: "u2", name: "Ana", role: "deployer" },
        { user_id: "u3", name: "Vera", role: "viewer" },
      ],
    },
    escalation: [{ user_id: "u9", name: "Olga", role: "owner" }],
    actions: CATALOG.map(([action]) => ({
      action,
      enabled: action === "deploy_critical",
      required: 1,
      approvers: [{ user_id: "u1", name: "Fernando", rules: ["team_role:maintainer"] }],
      count: 1,
      escalated: false,
      sole_approver: true,
      text: "Resolves to 1 person: Fernando.",
      warnings: [],
    })),
    ...over,
  };
}
