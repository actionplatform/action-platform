"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { api, type DeployResult, type Rollout } from "@/lib/api";
import { requireOrg, requireSignedIn } from "@/lib/session";
import { type ApprovalProjectPreview, v1 } from "@/lib/v1";
import { HISTORY_KINDS } from "./job-state";
import { rolloutsOf, runRolloutsOf } from "./load";
import type { RunsStatus, RunStatus } from "./poll";
import type { Control, DeploymentStep, StrategyDef, StrategySupport, JsonSchema } from "./strategies";

export async function startDeploy(projectId: string, registryId: string, stage: string, dryRun: boolean, version: string, forced: string | null = null, rollout: Rollout = {}, asked: string | null = null): Promise<Result<{ job: string; approval: string | null } | { dryRun: true; rows: DeployResult[] }>> {
  await requireOrg();
  if (!version) return { ok: false, error: "A deploy ships a release: pick one." };
  try {
    if (dryRun) {
      const rows = (await api.apps.preflight(projectId, registryId, stage, version, forced)) as DeployResult[];
      const refused = rows.find((r) => !r.ok);
      if (refused) return { ok: false, error: refused.error ?? `${refused.target} failed preflight` };
      return { ok: true, data: { dryRun: true, rows } };
    }
    const data = await api.apps.deployAsync(projectId, registryId, stage, version, forced, rollout, asked);
    return { ok: true, data: { job: data.job, approval: data.approval ?? null } };
  } catch (e) {
    return failed(e);
  }
}

export async function deployApprovers(projectId: string): Promise<Result<ApprovalProjectPreview | null>> {
  await requireOrg();
  try {
    const found = await v1.approvalPreview(projectId);
    return { ok: true, data: found.items.find((p) => p.project_id === projectId) ?? null };
  } catch (e) {
    return failed(e);
  }
}

export async function deployJob(projectId: string, id: string): Promise<Result<{ status: string; error: string | null; results: DeployResult[] }>> {
  await requireOrg();
  try {
    const job = await v1.job(id);
    if (job.status === "done") refreshProject(projectId);
    const results = Array.isArray(job.result) ? (job.result as DeployResult[]) : [];
    return { ok: true, data: { status: job.status, error: job.error ?? null, results } };
  } catch (e) {
    return failed(e);
  }
}

export async function rollbackPrompt(projectId: string, appId: string, target: string, stage: string | null): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await v1.rollbackPrompt(projectId, appId, target, stage);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}

export async function strategyCatalog(): Promise<Result<{ strategies: StrategyDef[]; safety: JsonSchema }>> {
  await requireOrg();
  try {
    const found = await v1.deployStrategies();
    return { ok: true, data: { strategies: found.strategies as StrategyDef[], safety: found.safety_schema as JsonSchema } };
  } catch (e) {
    return failed(e);
  }
}

export async function scopeStrategies(projectId: string, appId: string, scope: string): Promise<Result<StrategySupport[]>> {
  await requireOrg();
  try {
    return { ok: true, data: (await v1.scopeStrategies(projectId, appId, scope)) as StrategySupport[] };
  } catch (e) {
    return failed(e);
  }
}

export async function deploymentSteps(projectId: string, appId: string, deploymentId: string): Promise<Result<DeploymentStep[]>> {
  await requireOrg();
  try {
    return { ok: true, data: (await v1.deploymentSteps(projectId, appId, deploymentId)) as DeploymentStep[] };
  } catch (e) {
    return failed(e);
  }
}

export async function controlDeployment(projectId: string, appId: string, deploymentId: string, action: Control): Promise<Result<{ steps: DeploymentStep[]; status: string }>> {
  await requireOrg();
  try {
    const found = await v1.deploymentControl(projectId, appId, deploymentId, action);
    refreshProject(projectId);
    return { ok: true, data: { steps: found.steps as DeploymentStep[], status: found.deployment.status } };
  } catch (e) {
    return failed(e);
  }
}

export async function deployFixPrompt(projectId: string, appId: string, deploymentId: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await v1.deploymentPrompt(projectId, appId, deploymentId);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}


export async function runStatus(projectId: string, appId: string, jobId: string): Promise<Result<RunStatus>> {
  await requireSignedIn();
  try {
    const [job, rollouts] = await Promise.all([v1.job(jobId), rolloutsOf(projectId, appId, jobId)]);
    return { ok: true, data: { jobStatus: job.status, rollouts } };
  } catch (e) {
    return failed(e);
  }
}

export async function runsStatus(projectId: string, appId: string, registryId: string, page: number, per: number): Promise<Result<RunsStatus>> {
  await requireSignedIn();
  try {
    const [jobs, rollouts] = await Promise.all([v1.jobsPage(registryId, HISTORY_KINDS, page, per), runRolloutsOf(projectId, appId)]);
    return { ok: true, data: { jobs: jobs.items.map((j) => ({ id: j.id, status: j.status })), rollouts } };
  } catch (e) {
    return failed(e);
  }
}
