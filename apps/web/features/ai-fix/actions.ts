"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { v1, type AiFixKind, type AiFixRunRow } from "@/lib/v1";

export async function startAiFix(projectId: string, appId: string, kind: AiFixKind, run?: number, job?: string): Promise<Result<string>> {
  const { session } = await requireOrg();
  if (!session.grants["app.flow"]) return { ok: false, error: "You do not have permission to open a pull request." };
  try {
    const { job_id } = await v1.startAiFix(projectId, appId, { kind, run: run ?? null, job: job ?? "" });
    return { ok: true, data: job_id };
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
