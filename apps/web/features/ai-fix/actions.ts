"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { projectGrants } from "@/lib/projects";
import { requireOrg } from "@/lib/session";
import { v1, type AiFixKind, type AiFixQueuedRow, type AiFixRunRow } from "@/lib/v1";

export async function startAiFix(projectId: string, appId: string, kind: AiFixKind, run?: number, job?: string, pullRequest?: number): Promise<Result<AiFixQueuedRow>> {
  await requireOrg();
  if (!(await projectGrants(projectId))["app.flow"]) return { ok: false, error: "You do not have permission to open a pull request." };
  try {
    return { ok: true, data: await v1.startAiFix(projectId, appId, { kind, run: run ?? null, job: job ?? "", pull_request: pullRequest ?? null }) };
  } catch (e) {
    return failed(e);
  }
}

export async function aiFixRun(projectId: string, appId: string, jobId: string): Promise<Result<AiFixRunRow>> {
  await requireOrg();
  try {
    const run = await v1.aiFixRun(projectId, appId, jobId);
    if (run.pull_request) refreshProject(projectId);
    return { ok: true, data: run };
  } catch (e) {
    return failed(e);
  }
}

export async function cancelAiFix(projectId: string, appId: string, jobId: string): Promise<Result<AiFixRunRow>> {
  await requireOrg();
  try {
    return { ok: true, data: await v1.cancelAiFix(projectId, appId, jobId) };
  } catch (e) {
    return failed(e);
  }
}
