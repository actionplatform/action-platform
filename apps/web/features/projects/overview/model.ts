import type { DashboardEvent } from "@/lib/insights";
import type { ApprovalPolicies, FreezeRow } from "@/lib/v1";

export const ACTIVITY_SHOWN = 3;

export function recentActivity(groups: DashboardEvent[][], limit: number): DashboardEvent[] {
  return groups
    .flat()
    .sort((a, b) => (b.at ?? "").localeCompare(a.at ?? ""))
    .slice(0, limit);
}

export type DeployApproval = { label: string; required: number };

export function deployApprovalsOf(policy: ApprovalPolicies): DeployApproval[] {
  return policy.actions.filter((a) => a.kind === "deploy" && a.enabled).map((a) => ({ label: a.label, required: a.required }));
}

export function wallClock(date: Date, timeZone: string): string {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(date).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

export function freezesReaching(freezes: FreezeRow[], projectId: string, appId: string, now: string): FreezeRow[] {
  return freezes.filter((f) => f.enabled && (f.repeat === "weekly" || f.ends_at.slice(0, 16) > now) && (f.project_id === null || f.project_id === projectId) && (f.app_ids.length === 0 || f.app_ids.includes(appId)));
}
