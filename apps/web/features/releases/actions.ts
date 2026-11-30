"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { api, type ReleasePreview } from "@/lib/api";
import { requireOrg } from "@/lib/session";
import type { Held } from "@/lib/types";
import { v1, type ReleaseNotesRow } from "@/lib/v1";

export async function nextVersion(projectId: string, registryId: string, level: string, branch: string | null = null, component: string | null = null): Promise<Result<{ current: string; next: string; branch: string; prerelease: boolean }>> {
  await requireOrg();
  try {
    return { ok: true, data: await api.apps.nextVersion(projectId, registryId, level, branch, component) };
  } catch (e) {
    return failed(e);
  }
}


export async function previewRelease(projectId: string, registryId: string, level: string, branch: string | null = null, component: string | null = null): Promise<Result<ReleasePreview>> {
  await requireOrg();
  try {
    return { ok: true, data: await api.apps.release(projectId, registryId, level, true, branch, { component }) };
  } catch (e) {
    return failed(e);
  }
}


export type ReleaseExtra = { name?: string | null; notes?: string | null; latest?: boolean; component?: string | null };


export async function runRelease(projectId: string, _appId: string, registryId: string, level: string, branch: string | null = null, extra: ReleaseExtra = {}): Promise<Result<{ job: string; held: Held | null }>> {
  await requireOrg();
  try {
    const data = await api.apps.releaseAsync(projectId, registryId, level, branch, extra);
    return { ok: true, data: { job: data.job, held: data.approval ? { approval: data.approval, message: data.message ?? `waiting for approval: ${data.approval}` } : null } };
  } catch (e) {
    return failed(e);
  }
}


export async function releaseJob(projectId: string, id: string): Promise<Result<{ status: string; error: string | null; result: ReleasePreview | null }>> {
  await requireOrg();
  try {
    const job = await v1.job(id);
    if (job.status === "done") refreshProject(projectId);
    const result = job.result && typeof job.result === "object" && "next" in (job.result as object) ? (job.result as ReleasePreview) : null;
    return { ok: true, data: { status: job.status, error: job.error ?? null, result } };
  } catch (e) {
    return failed(e);
  }
}



export async function releaseNotes(projectId: string, appId: string, tag: string, resultId: string, dryRun: boolean): Promise<Result<ReleaseNotesRow>> {
  await requireOrg();
  try {
    const data = await v1.releaseNotes(projectId, appId, tag, resultId, dryRun);
    if (!dryRun) refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}
