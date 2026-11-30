import type { DashboardEvent } from "@/lib/insights";
import type { ApprovalPolicies, DeploymentRow, FreezeRow } from "@/lib/v1";
import type { Scope } from "@/lib/scopes";

const SHIPPED = new Set(["success", "verified", "unverified"]);

export type Running = { target: string; version: string; at: string | null };
export type LastDeploy = { target: string; version: string; status: string; at: string | null; jobId: string | null };
export type Environment = { name: string; kind: string; criticality: string; running: Running[]; last: LastDeploy | null };

function whenOf(d: DeploymentRow): string | null {
  return d.finished_at ?? d.started_at ?? d.synced_at ?? null;
}

function newestFirst(rows: DeploymentRow[]): DeploymentRow[] {
  return [...rows].sort((a, b) => (whenOf(b) ?? "").localeCompare(whenOf(a) ?? ""));
}

export function environmentsOf(scopes: Scope[], deployments: DeploymentRow[]): Environment[] {
  const sorted = newestFirst(deployments);
  return scopes.map((scope) => {
    const mine = sorted.filter((d) => d.stage === scope.name);
    const running = new Map<string, Running>();
    for (const d of mine) if (SHIPPED.has(d.status) && !running.has(d.target)) running.set(d.target, { target: d.target, version: d.version, at: whenOf(d) });
    const latest = mine[0];
    const last = latest ? { target: latest.target, version: latest.version, status: latest.status, at: whenOf(latest), jobId: latest.job_id ?? null } : null;
    return { name: scope.name, kind: scope.kind, criticality: scope.criticality, running: [...running.values()], last };
  });
}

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
