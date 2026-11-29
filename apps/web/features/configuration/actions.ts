"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { api } from "@/lib/api";
import { type DeployTargetList, type DeployTargetRequest, v1 } from "@/lib/v1";
import { requireOrg } from "@/lib/session";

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



export async function addDeployTarget(projectId: string, appId: string, body: DeployTargetRequest): Promise<Result<DeployTargetList>> {
  await requireOrg();
  try {
    const data = await v1.addDeployTarget(projectId, appId, body);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function updateDeployTarget(projectId: string, appId: string, name: string, body: DeployTargetRequest): Promise<Result<DeployTargetList>> {
  await requireOrg();
  try {
    const data = await v1.updateDeployTarget(projectId, appId, name, body);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}


export async function removeDeployTarget(projectId: string, appId: string, name: string): Promise<Result> {
  await requireOrg();
  try {
    await v1.removeDeployTarget(projectId, appId, name);
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}


export async function applyTargetOverlay(projectId: string, appId: string, name: string): Promise<Result<DeployTargetList>> {
  await requireOrg();
  try {
    const data = await v1.applyTargetOverlay(projectId, appId, name);
    refreshProject(projectId);
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}
