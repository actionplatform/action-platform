import type { DeployResult } from "@/lib/api";
import { elapsed as elapsedSince, utc } from "@/lib/time";
import type { JobRow } from "@/lib/v1";
import type { RunRollout } from "./load";
import { ACTIVE_STATES, STATE_LABELS, STATE_TONES } from "./strategies";

export type Status = { tone: "danger" | "warning" | "success" | "neutral"; label: string };
export type RolloutStatus = { tone: Status["tone"] | "info"; label: string };

export function rowsOf(job: JobRow): DeployResult[] {
  return Array.isArray(job.result) ? (job.result as DeployResult[]) : [];
}

export function statusOf(job: JobRow): Status {
  if (job.status === "queued" && job.no_worker) return { tone: "warning", label: "No worker running" };
  if (job.status === "queued") return { tone: "neutral", label: "Queued" };
  if (job.status === "running") return { tone: "warning", label: "Running" };
  if (job.status === "failed" || rowsOf(job).some((r) => !r.ok)) return { tone: "danger", label: "Failed" };
  return { tone: "success", label: "Successful" };
}

export function listedStatus(job: JobRow, rollout?: RunRollout): Status | RolloutStatus {
  if (!rollout || (rollout.strategy === "recreate" && !ACTIVE_STATES.includes(rollout.status))) return statusOf(job);
  return { tone: STATE_TONES[rollout.status] ?? "neutral", label: STATE_LABELS[rollout.status] ?? rollout.status };
}

export function errorOf(job: JobRow): string | null {
  return job.error ?? rowsOf(job).find((r) => r.error)?.error ?? null;
}

export function versionOf(job: JobRow): string | null {
  return rowsOf(job)[0]?.version || job.version || null;
}

export const TEAR_DOWN_KINDS = ["destroy", "destroy_scope"];
export const HISTORY_KINDS = ["deploy", ...TEAR_DOWN_KINDS].join(",");

export function tearsDown(job: JobRow): boolean {
  return TEAR_DOWN_KINDS.includes(job.kind);
}

export function typeOf(job: JobRow): string {
  return tearsDown(job) ? "Tear down" : job.dry_run ? "Preflight" : "Deploy";
}

export function canRedeploy(job: JobRow, canDeploy: boolean): boolean {
  return canDeploy && !tearsDown(job) && !!versionOf(job);
}

export function when(d: string | null | undefined): string {
  if (!d) return "—";
  const t = new Date(d);
  return Number.isNaN(t.getTime()) ? d : t.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function elapsed(job: JobRow, now: number): string {
  const end = job.finished_at ? utc(job.finished_at).getTime() : job.status === "running" ? now : null;
  return end === null ? "—" : elapsedSince(job.started_at ?? job.created_at, end);
}

export function deploymentHref(base: string, id: string, approval: string | null = null): string {
  return `${base}/deployments/${encodeURIComponent(id)}${approval ? `?approval=${encodeURIComponent(approval)}` : ""}`;
}

export function approvalOf(job: JobRow, asked: string | string[] | undefined = undefined): string | null {
  const given = Array.isArray(asked) ? asked[0] : asked;
  const result = job.result;
  if (result && typeof result === "object" && !Array.isArray(result)) {
    const found = (result as { approval?: unknown }).approval;
    if (typeof found === "string" && found) return found;
  }
  return given || null;
}

export function releaseTag(version: string): string {
  return /^v\d/.test(version) || version.includes("/") ? version : `v${version}`;
}

export type FailedDeployment = { id: string; target: string };

export const FAILED_STATUSES = ["failure", "rolled_back"];
