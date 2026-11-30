import type { ApprovalRow } from "@/lib/v1";

export function approvalRow(over: Partial<ApprovalRow> = {}): ApprovalRow {
  return {
    id: "r1",
    kind: "deploy",
    action: "deploy_critical",
    title: "stackin-api 0.71.0 → prod",
    status: "pending",
    project: { id: "p1", name: "stackin-core" },
    team: { id: "t1", name: "platform" },
    app: { id: "a1", name: "stackin-api" },
    scope: "prod",
    criticality: "critical",
    version: "0.71.0",
    requested_by: { user_id: "u2", name: "Ana" },
    requested_via: "web",
    agent: false,
    created_at: "2026-11-30T10:00:00Z",
    opened_at: "2026-11-30T10:01:00Z",
    expires_at: "2026-12-01T10:00:00Z",
    decided_at: null,
    emailed_at: "2026-11-30T10:01:00Z",
    reason: null,
    required: 1,
    approvals: 0,
    escalated: false,
    approvers: [
      { user_id: "u1", name: "Bruno", rules: ["team_role:maintainer"], decision: null, eligible: true },
      { user_id: "u2", name: "Ana", rules: ["team_role:deployer"], decision: null, eligible: false },
    ],
    decisions: [],
    policy: { source: "organization", action: "deploy_critical", enabled: true, required: 1, roles: ["maintainer"], member_ids: [], escalated: false },
    snapshot: {
      tag: "v0.71.0",
      sha: "abcdef1234567890",
      newest_release: "v0.71.0",
      head: "abcdef1234567890",
      live_version: "0.70.3",
      readiness: { verdict: "ok", failing: [], checks: [{ id: "ci.green", ok: true, detail: "CI passed" }, { id: "db.migrations", ok: false, severity: "warning", detail: "Has database migrations" }] },
      dry_run: [{ target: "prod-lambda", ok: true, version: "0.71.0" }],
      deployments: [],
    },
    can_decide: true,
    why_not: null,
    ...over,
  };
}

export function releaseRow(over: Partial<ApprovalRow> = {}): ApprovalRow {
  return approvalRow({
    id: "r3",
    kind: "release",
    action: "release",
    title: "stackin-api 0.72.0 from main",
    scope: null,
    criticality: null,
    version: null,
    snapshot: {
      branch: "main",
      sha: "1234567890abcdef",
      current: "0.71.0",
      next: "0.72.0",
      prerelease: false,
      dry_run: { current: "0.71.0", next: "0.72.0", branch: "main", prerelease: false, dry_run: true, changelog: "## 0.72.0\n\n- feat: counts", steps: ["Bump LAST_VERSION", "Tag v0.72.0"] },
    },
    ...over,
  });
}

export function mergeRow(over: Partial<ApprovalRow> = {}): ApprovalRow {
  return approvalRow({
    id: "r4",
    kind: "merge",
    action: "merge",
    title: "stackin-api #42 → main",
    scope: null,
    criticality: null,
    version: null,
    snapshot: { number: 42, url: "https://github.com/acme/stackin-api/pull/42", head: "release/0.72.0", base: "main", sha: "fedcba9876543210", method: "merge", ok: false, problems: ["CI is still running"], dry_run: {} },
    ...over,
  });
}

export function teamRow(over: Partial<ApprovalRow> = {}): ApprovalRow {
  return approvalRow({
    id: "r5",
    kind: "team_membership",
    action: "team_membership",
    title: "Ana in platform: developer → maintainer",
    project: null,
    app: null,
    scope: null,
    criticality: null,
    version: null,
    snapshot: { change: "team.role", team: { id: "t1", name: "platform" }, member: { id: "u2", name: "Ana" }, before: "developer", after: "maintainer" },
    ...over,
  });
}

export function settingsRow(over: Partial<ApprovalRow> = {}): ApprovalRow {
  return approvalRow({
    id: "r6",
    kind: "app_settings",
    action: "app_settings",
    title: "stackin-api: change scope prod",
    scope: null,
    criticality: null,
    version: null,
    snapshot: {
      change: "scope.update",
      app: { id: "a1", name: "stackin-api" },
      name: "prod",
      before: { name: "prod", kind: "web", criticality: "high" },
      after: { name: "prod", kind: "web", criticality: "critical" },
    },
    ...over,
  });
}
