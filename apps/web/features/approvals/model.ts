import { approvalPath } from "@/lib/held";
import { relativeTime, utc } from "@/lib/time";
import type { ApprovalApprover, ApprovalCounts, ApprovalEvent, ApprovalRow } from "@/lib/v1";

export type Tone = "neutral" | "success" | "warning" | "danger" | "info";
export type ApprovalTab = "pending" | "history";

export const APPROVAL_TABS: { id: ApprovalTab; label: string }[] = [
  { id: "pending", label: "Pending" },
  { id: "history", label: "History" },
];

const STATUS: Record<ApprovalRow["status"], { label: string; tone: Tone }> = {
  pending: { label: "Pending", tone: "info" },
  approved: { label: "Approved", tone: "success" },
  rejected: { label: "Rejected", tone: "danger" },
  expired: { label: "Expired", tone: "neutral" },
  cancelled: { label: "Cancelled", tone: "warning" },
};

const KIND: Record<ApprovalRow["kind"], { label: string; effect: string }> = {
  deploy: { label: "Deploy", effect: "On approval the deploy runs for real, exactly as the dry run below." },
  rollback: { label: "Rollback", effect: "On approval the older release is deployed, exactly as the dry run below." },
  release: { label: "Release", effect: "On approval the version and its tag are created." },
  merge: { label: "Merge", effect: "On approval the pull request is merged into the default branch." },
  team_membership: { label: "Team membership", effect: "On approval the team membership changes." },
  app_settings: { label: "App settings", effect: "On approval the app settings change." },
  repo_settings: { label: "Repository settings", effect: "On approval the repository settings change on the code host." },
};

const ROLE_RULE: Record<string, string> = { maintainer: "Maintainer", deployer: "Deployer", developer: "Developer" };

export const approvalHref = approvalPath;

export function pickApprovalTab(raw: string | string[] | undefined): ApprovalTab {
  const value = Array.isArray(raw) ? raw[0] : raw;
  return value === "history" ? "history" : "pending";
}

export function tabCount(counts: ApprovalCounts, tab: ApprovalTab): number {
  return tab === "pending" ? counts.pending : counts.history;
}

export function badgeCount(counts: Pick<ApprovalCounts, "to_decide"> | null | undefined): number {
  return Math.max(0, counts?.to_decide ?? 0);
}

export function statusOf(status: ApprovalRow["status"]): { label: string; tone: Tone } {
  return STATUS[status] ?? { label: status, tone: "neutral" };
}

export function kindLabel(kind: ApprovalRow["kind"]): string {
  return KIND[kind]?.label ?? kind;
}

export function isDeploy(kind: ApprovalRow["kind"]): boolean {
  return kind === "deploy" || kind === "rollback";
}

export function kindEffect(kind: ApprovalRow["kind"]): string {
  return KIND[kind]?.effect ?? "";
}

export function requesterOf(row: Pick<ApprovalRow, "requested_by" | "requested_via" | "agent">): string {
  const name = row.requested_by?.name ?? "Someone";
  if (row.agent) return `${name} through ${row.requested_via ?? "an agent session"}`;
  if (row.requested_via === "platform") return `${name} through the platform`;
  return name;
}

export function ruleLabel(rule: string): string {
  if (rule.startsWith("team_role:")) return ROLE_RULE[rule.slice(10)] ?? rule.slice(10);
  if (rule.startsWith("member:")) return "Named approver";
  if (rule.startsWith("escalation:")) return "Owner or admin";
  return rule;
}

export function approverNote(approver: ApprovalApprover, requesterId: string | null | undefined): string | null {
  if (approver.eligible) return null;
  if (approver.user_id === requesterId) return "Requester: cannot approve their own request while another approver exists";
  return "Cannot decide";
}

export type Gate = { show: true } | { show: false; reason: string };

export function decisionGate(row: Pick<ApprovalRow, "status" | "can_decide" | "why_not">): Gate {
  if (row.status !== "pending") return { show: false, reason: `This request is ${statusOf(row.status).label.toLowerCase()}; it can no longer be decided.` };
  if (row.can_decide) return { show: true };
  return { show: false, reason: sentence(row.why_not ?? "You cannot decide this request.") };
}

export function sentence(text: string): string {
  const trimmed = text.trim();
  if (!trimmed) return trimmed;
  const head = trimmed[0].toUpperCase() + trimmed.slice(1);
  return /[.!?]$/.test(head) ? head : `${head}.`;
}

export function progressText(row: Pick<ApprovalRow, "approvals" | "required">): string {
  return `${row.approvals} of ${row.required} approval${row.required === 1 ? "" : "s"}`;
}

export function outcomeText(row: Pick<ApprovalRow, "kind" | "status" | "decisions" | "reason">): string | null {
  if (row.status === "pending") return null;
  const last = [...row.decisions].reverse().find((d) => d.decision === row.status);
  const by = last?.name ? ` by ${last.name}` : "";
  if (row.status === "approved") return `Approved${by}. What was shown runs now.`;
  if (row.status === "rejected") return `Rejected${by}. Nothing runs.`;
  if (row.status === "expired") return `Expired before enough approvals arrived. Nothing runs.${row.reason ? ` ${sentence(row.reason)}` : ""}`;
  return `Cancelled${row.reason ? `: ${row.reason}` : ""}. Nothing runs; ask again${isDeploy(row.kind) ? " to deploy" : ""}.`;
}

export type Check = { id: string; ok: boolean; detail: string; severity: string; fix: string | null };
export type Readiness = { verdict: string; failing: string[]; checks: Check[] };
export type DryRunRow = { target: string; ok: boolean; version: string | null; error: string | null; url: string | null };
export type Snapshot = {
  tag: string | null;
  sha: string | null;
  newestRelease: string | null;
  head: string | null;
  liveVersion: string | null;
  readiness: Readiness | null;
  dryRun: DryRunRow[] | null;
  reason: string | null;
};

function text(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

function record(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}

function checkOf(value: unknown): Check | null {
  const c = record(value);
  if (!c) return null;
  return { id: text(c.id) ?? text(c.name) ?? "check", ok: c.ok !== false, detail: text(c.detail) ?? "", severity: text(c.severity) ?? "error", fix: text(c.fix) };
}

function dryRunRow(value: unknown): DryRunRow | null {
  const r = record(value);
  if (!r) return null;
  return { target: text(r.target) ?? "target", ok: r.ok !== false, version: text(r.version), error: text(r.error), url: text(r.url) };
}

export function snapshotOf(raw: Record<string, unknown> | null | undefined): Snapshot {
  const s = raw ?? {};
  const r = record(s.readiness);
  const checks = Array.isArray(r?.checks) ? r.checks.map(checkOf).filter((c): c is Check => c !== null) : [];
  const dry = s.dry_run;
  const rows = Array.isArray(dry) ? dry.map(dryRunRow).filter((d): d is DryRunRow => d !== null) : record(dry) ? [dryRunRow(dry)!] : null;
  return {
    tag: text(s.tag),
    sha: text(s.sha),
    newestRelease: text(s.newest_release),
    head: text(s.head),
    liveVersion: text(s.live_version),
    readiness: r ? { verdict: text(r.verdict) ?? "pending", failing: Array.isArray(r.failing) ? r.failing.map(String) : [], checks } : null,
    dryRun: rows,
    reason: text(s.reason),
  };
}

export function checkTone(check: Check): Tone {
  if (check.ok) return "success";
  return check.severity === "warning" ? "warning" : "danger";
}

export function verdictText(verdict: string): string {
  if (verdict === "ok") return "Ready";
  if (verdict === "blocked") return "Blocked";
  return "Not checked yet";
}

export function policyText(policy: Record<string, unknown>): string {
  const parts: string[] = [];
  const source = text(policy.source);
  parts.push(source === "project" ? "The project's own policy" : source === "organization" ? "The organization's policy" : "The default policy");
  if (policy.held_by_freeze) parts.push("held by a freeze");
  if (policy.asked_by_request) parts.push("asked for by the request");
  if (policy.escalated) parts.push("escalated to the organization's owners and admins");
  return parts.join(", ");
}

export function fromNow(iso: string, now = Date.now()): string {
  const at = utc(iso).getTime();
  if (at <= now) return relativeTime(iso, now);
  const m = Math.round((at - now) / 60000);
  if (m < 60) return `in ${Math.max(1, m)} min`;
  const h = Math.round(m / 60);
  if (h < 48) return `in ${h} ${h === 1 ? "hour" : "hours"}`;
  const d = Math.round(h / 24);
  return `in ${d} days`;
}

export function stamp(iso: string): string {
  return `${utc(iso).toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

export function shortSha(sha: string | null): string | null {
  return sha ? sha.slice(0, 7) : null;
}

function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function named(value: unknown): string | null {
  return text(record(value)?.name);
}

export type ReleaseShown = { branch: string | null; sha: string | null; current: string | null; next: string | null; prerelease: boolean; changelog: string | null; steps: string[] };

export function releaseOf(raw: Record<string, unknown> | null | undefined): ReleaseShown {
  const s = raw ?? {};
  const dry = record(s.dry_run);
  return {
    branch: text(s.branch) ?? text(dry?.branch),
    sha: text(s.sha),
    current: text(s.current) ?? text(dry?.current),
    next: text(s.next) ?? text(dry?.next),
    prerelease: (s.prerelease ?? dry?.prerelease) === true,
    changelog: text(dry?.changelog),
    steps: list(dry?.steps).map(String),
  };
}

export type MergeShown = { number: number | null; url: string | null; head: string | null; base: string | null; sha: string | null; method: string | null; ok: boolean | null; problems: string[] };

export function mergeOf(raw: Record<string, unknown> | null | undefined): MergeShown {
  const s = raw ?? {};
  return {
    number: typeof s.number === "number" ? s.number : null,
    url: text(s.url),
    head: text(s.head),
    base: text(s.base),
    sha: text(s.sha),
    method: text(s.method),
    ok: typeof s.ok === "boolean" ? s.ok : null,
    problems: list(s.problems).map(String),
  };
}

export type DiffRow = { key: string; before: string | null; after: string | null; changed: boolean };
export type ChangeShown = { change: string | null; label: string; subject: { label: string; value: string }[]; rows: DiffRow[] };

const CHANGE: Record<string, string> = {
  "team.add": "Add a member to a team",
  "team.role": "Change a member's team role",
  "team.remove": "Remove a member from a team",
  "project.team": "Change the team that owns a project",
  "scope.create": "Add a scope",
  "scope.update": "Change a scope",
  "scope.delete": "Remove a scope",
  "target.add": "Add a deploy target",
  "target.update": "Change a deploy target",
  "target.remove": "Remove a deploy target",
  "protection.set": "Set branch protection",
  "repo_settings.set": "Change repository settings",
};

export function changeLabel(change: string | null): string {
  return change ? CHANGE[change] ?? change : "Change";
}

export function valueText(value: unknown): string | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map((v) => valueText(v) ?? "").filter(Boolean).join(", ") || null;
  return JSON.stringify(value);
}

function row(key: string, before: string | null, after: string | null): DiffRow {
  return { key, before, after, changed: before !== after };
}

export function diffRows(before: unknown, after: unknown): DiffRow[] {
  const b = record(before);
  const a = record(after);
  if (!b && !a) return [row("Value", valueText(before), valueText(after))];
  const keys = [...new Set([...Object.keys(b ?? {}), ...Object.keys(a ?? {})])];
  return keys.map((k) => row(k, valueText(b?.[k]), valueText(a?.[k])));
}

function enforceText(value: unknown): string {
  if (value === true) return "On";
  if (value === false) return "Off";
  return "Organization default";
}

function subject(label: string, value: string | null): { label: string; value: string }[] {
  return value ? [{ label, value }] : [];
}

export function changeOf(raw: Record<string, unknown> | null | undefined): ChangeShown {
  const s = raw ?? {};
  const change = text(s.change);
  const label = changeLabel(change);
  if (change === "project.team") {
    const before = text(s.before_name) ?? (s.before ? text(s.before) : null) ?? "No team";
    const after = text(s.after_name) ?? (s.after ? text(s.after) : null) ?? "No team";
    return { change, label, subject: subject("Project", named(s.project)), rows: [row("Team", before, after)] };
  }
  if (change?.startsWith("team.")) {
    return { change, label, subject: [...subject("Member", named(s.member)), ...subject("Team", named(s.team))], rows: [row("Team role", text(s.before), text(s.after))] };
  }
  if (change === "repo_settings.set") {
    const rows = list(s.repos).flatMap((entry) => {
      const r = record(entry);
      const after = record(r?.after) ?? {};
      const before = record(r?.before) ?? {};
      return Object.keys(after).map((field) => row(`${text(r?.repo) ?? "Repository"}: ${field}`, valueText(before[field]), valueText(after[field])));
    });
    return { change, label, subject: [...subject("Host", text(s.host)), ...subject("Organization", text(s.org))], rows };
  }
  const where = [...subject("App", named(s.app)), ...subject(change?.startsWith("target.") ? "Deploy target" : "Scope", change === "protection.set" ? null : text(s.name))];
  if (change === "protection.set") return { change, label, subject: where, rows: [row("Enforce", enforceText(s.before), enforceText(s.after))] };
  return { change, label, subject: where, rows: diffRows(s.before, s.after) };
}

export type RunOutcome = { tone: Tone; label: string; detail: string | null; job: string | null };

export function runOutcomeOf(kind: ApprovalRow["kind"], raw: Record<string, unknown> | null | undefined): RunOutcome | null {
  const o = record(raw?.outcome);
  if (!o) return null;
  const job = text(o.job);
  if (o.running === true) return { tone: "info", label: "Running", detail: "The approved call is running now.", job };
  if (o.ok === false) return { tone: "danger", label: "Failed", detail: text(o.error) ?? "The approved call failed.", job };
  if (o.ok !== true) return null;
  if (kind === "release") return { tone: "success", label: "Ran", detail: text(o.next) ? `Released ${text(o.next)}.` : "Released.", job };
  if (kind === "merge") {
    if (o.merged === false) return { tone: "warning", label: "Ran", detail: "The code host did not merge it.", job };
    const sha = shortSha(text(o.merge_sha));
    return { tone: "success", label: "Ran", detail: sha ? `Merged as ${sha}.` : "Merged.", job };
  }
  return { tone: "success", label: "Ran", detail: "Applied as shown.", job };
}

export type TimelineRow = { key: string; at: string; label: string; tone: Tone; job: string | null; detail: string | null };

const EVENT_LABEL: Record<string, { label: string; tone: Tone }> = {
  "approval.requested": { label: "Requested", tone: "info" },
  "approval.expiring": { label: "Reminder sent", tone: "neutral" },
};

function eventOf(e: ApprovalEvent): { label: string; tone: Tone } {
  if (e.kind === "approval.executed") return e.outcome === "ok" ? { label: "Ran", tone: "success" } : { label: "Run failed", tone: "danger" };
  if (e.kind === "approval.decided" || e.kind === "approval.cancelled") return e.status && e.status in STATUS ? STATUS[e.status as ApprovalRow["status"]] : { label: "Decided", tone: "neutral" };
  return EVENT_LABEL[e.kind] ?? { label: e.kind, tone: "neutral" };
}

export function timelineOf(events: ApprovalEvent[] | null | undefined): TimelineRow[] {
  return (events ?? []).map((e, i) => ({ key: `${e.kind}-${i}`, at: e.at, ...eventOf(e), job: e.job ?? null, detail: e.detail ?? null }));
}

export function summaryOf(row: Pick<ApprovalRow, "kind" | "snapshot">): string | null {
  if (row.kind === "release") {
    const r = releaseOf(row.snapshot);
    if (!r.next) return null;
    return `${r.current ? `${r.current} to ` : ""}${r.next}${r.branch ? ` from ${r.branch}` : ""}`;
  }
  if (row.kind === "merge") {
    const m = mergeOf(row.snapshot);
    if (m.number === null) return null;
    return `#${m.number}${m.head && m.base ? `, ${m.head} into ${m.base}` : ""}`;
  }
  if (row.kind === "team_membership" || row.kind === "app_settings" || row.kind === "repo_settings") {
    const c = changeOf(row.snapshot);
    return c.change ? c.label : null;
  }
  return null;
}

export function whereOf(row: Pick<ApprovalRow, "project" | "team">): { label: string; value: string; team: string | null } {
  if (row.project) return { label: "Project", value: row.project.name, team: row.team?.name ?? null };
  return { label: "Team", value: row.team?.name ?? "None", team: null };
}
