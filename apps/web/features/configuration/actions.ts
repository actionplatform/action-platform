"use server";

import { type HeldResult, settle } from "@/lib/held";
import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { api } from "@/lib/api";
import { type ChangeMergeRow, type ChangeMode, type ChangeRunRow, type DeployTargetList, type DeployTargetRequest, type NameMoveRow, v1 } from "@/lib/v1";
import { requireOrg, requireSignedIn } from "@/lib/session";

export async function saveManifest(projectId: string, registryId: string, content: string): Promise<Result<{ content: string; mirrored?: boolean | null }>> {
  await requireOrg();
  try {
    const data = await api.apps.writeManifest(projectId, registryId, content);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function exportManifest(projectId: string, registryId: string): Promise<Result<{ content: string; mirrored?: boolean | null }>> {
  await requireOrg();
  try {
    const data = await api.apps.exportManifest(projectId, registryId);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function setCloudTarget(projectId: string, registryId: string, target: string, source: string | null = null): Promise<Result<{ target: string }>> {
  await requireOrg();
  try {
    const data = (await api.apps.setCloud(projectId, registryId, target, source)) as { target: string };
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function addService(projectId: string, registryId: string, name: string, provider: string | null, source: string | null = null): Promise<Result<{ name: string }>> {
  await requireOrg();
  try {
    const data = (await api.apps.addService(projectId, registryId, name, provider, source)) as { name: string };
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export type CommitInput = { message: string; push: boolean; branch: { kind: string; code: string; slug: string } | null; pullRequest: boolean };


export async function commitChanges(projectId: string, _appId: string, registryId: string, input: CommitInput): Promise<Result<{ sha: string; branch: string; pushed: boolean; pull_request?: { number: number; url: string } | null }>> {
  await requireOrg();
  try {
    const data = await api.apps.commit(projectId, registryId, {
      message: input.message,
      push: input.push,
      branch: input.branch ? { kind: input.branch.kind, code: input.branch.code, slug: input.branch.slug || null } : null,
      pull_request: input.pullRequest,
    });
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function discardChanges(projectId: string, registryId: string): Promise<Result<{ files: string[]; clean: boolean }>> {
  await requireOrg();
  try {
    const data = await api.apps.discard(projectId, registryId);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}



export async function addDeployTarget(projectId: string, appId: string, body: DeployTargetRequest): Promise<HeldResult<DeployTargetList>> {
  await requireOrg();
  try {
    const r = settle<DeployTargetList>(await v1.addDeployTarget(projectId, appId, body));
    refreshProject(projectId);
    return r;
  } catch (e) {
    return failed(e);
  }
}


export async function updateDeployTarget(projectId: string, appId: string, name: string, body: DeployTargetRequest): Promise<HeldResult<DeployTargetList>> {
  await requireOrg();
  try {
    const r = settle<DeployTargetList>(await v1.updateDeployTarget(projectId, appId, name, body));
    refreshProject(projectId);
    return r;
  } catch (e) {
    return failed(e);
  }
}


export async function removeDeployTarget(projectId: string, appId: string, name: string): Promise<HeldResult> {
  await requireOrg();
  try {
    const r = settle<null>((await v1.removeDeployTarget(projectId, appId, name)) ?? null);
    refreshProject(projectId);
    return r;
  } catch (e) {
    return failed(e);
  }
}


export async function migrateName(projectId: string, appId: string, target: string, scope: string, dryRun: boolean): Promise<Result<NameMoveRow>> {
  await requireOrg();
  try {
    const data = await v1.migrateName(projectId, appId, target, scope, dryRun);
    if (!dryRun) refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export type ChangeRunInput = { mode: ChangeMode; overlay: string | null; release: boolean; scope: string | null };


export async function startChangeRun(projectId: string, appId: string, input: ChangeRunInput): Promise<Result<ChangeRunRow>> {
  await requireOrg();
  try {
    const data = await v1.startChangeRun(projectId, appId, { mode: input.mode, overlay: input.overlay, release: input.release, scope: input.release ? input.scope : null });
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function changeRuntime(projectId: string, appId: string, runtime: string, mode: ChangeMode): Promise<Result<ChangeRunRow>> {
  await requireOrg();
  try {
    const data = await v1.changeRuntime(projectId, appId, { runtime, mode });
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function mergeChangeRun(projectId: string, appId: string, runId: string, dryRun: boolean): Promise<Result<ChangeMergeRow>> {
  await requireOrg();
  try {
    const data = await v1.mergeChangeRun(projectId, appId, runId, dryRun);
    if (!dryRun) refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function changeRunStatus(projectId: string, appId: string, runId: string): Promise<Result<ChangeRunRow>> {
  await requireSignedIn();
  try {
    return { ok: true, data: await v1.changeRun(projectId, appId, runId) };
  } catch (e) {
    return failed(e);
  }
}

export async function setChangeFlow(mode: ChangeMode): Promise<Result<ChangeMode>> {
  await requireOrg();
  try {
    const data = await v1.setChangeFlow(mode);
    return { ok: true, data: data.mode };
  } catch (e) {
    return failed(e);
  }
}
