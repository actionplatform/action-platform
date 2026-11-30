import { cache } from "react";
import { v1 } from "@/lib/v1";
import { FAILED_STATUSES, type FailedDeployment } from "./job-state";
import { type RollbackPair, rollbackPairs } from "./targets";
import type { RolloutView } from "./rollout-panel";
import type { Config, DeploymentStep, Safety } from "./strategies";

export type RunRollout = { strategy: string; status: string };

const deploymentsFound = cache((projectId: string, appId: string) => v1.deployments(projectId, appId).catch(() => null));

async function deploymentsOf(projectId: string, appId: string) {
  const found = await deploymentsFound(projectId, appId);
  return found && "deployments" in found ? found.deployments : [];
}

export async function rolloutsOf(projectId: string, appId: string, jobId: string): Promise<RolloutView[]> {
  const mine = (await deploymentsOf(projectId, appId)).filter((d) => d.job_id === jobId);
  if (mine.length === 0) return [];
  const steps = await v1.deploymentsSteps(projectId, appId, mine.map((d) => d.id)).catch(() => ({}) as Record<string, unknown[]>);
  return mine
    .map((d) => ({ id: d.id, target: d.target, status: d.status, strategy: d.strategy, strategy_config: (d.strategy_config ?? null) as Config | null, safety: (d.safety ?? null) as Partial<Safety> | null, steps: (steps[d.id] ?? []) as DeploymentStep[], traffic: d.traffic ?? null }))
    .filter((r) => r.steps.length > 0);
}

export async function runRolloutsOf(projectId: string, appId: string): Promise<Record<string, RunRollout>> {
  const out: Record<string, RunRollout> = {};
  for (const d of await deploymentsOf(projectId, appId)) {
    if (!d.job_id) continue;
    const known = out[d.job_id];
    if (!known || known.strategy === "recreate") out[d.job_id] = { strategy: d.strategy, status: d.status };
  }
  return out;
}

export async function failedOf(projectId: string, appId: string, jobId: string): Promise<FailedDeployment[]> {
  return (await deploymentsOf(projectId, appId)).filter((d) => d.job_id === jobId && FAILED_STATUSES.includes(d.status)).map((d) => ({ id: d.id, target: d.target }));
}

export async function rollbackPairsOf(projectId: string, appId: string): Promise<RollbackPair[]> {
  return rollbackPairs(await deploymentsFound(projectId, appId));
}
