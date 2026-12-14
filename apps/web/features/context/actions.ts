"use server";

import type { ContextEntry, ContextEntryChange, ContextEntryRequest } from "@/lib/api/context";
import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export async function createEntry(projectId: string, appId: string | null, body: ContextEntryRequest): Promise<Result<ContextEntry>> {
  await requireOrg();

  try {
    const data = await v1.createContextEntry(projectId, appId, body);
    refreshProject(projectId);

    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function changeEntry(projectId: string, appId: string | null, entryId: string, body: ContextEntryChange): Promise<Result<ContextEntry>> {
  await requireOrg();

  try {
    const data = await v1.changeContextEntry(projectId, appId, entryId, body);
    refreshProject(projectId);

    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function deleteEntry(projectId: string, appId: string | null, entryId: string): Promise<Result> {
  await requireOrg();

  try {
    await v1.deleteContextEntry(projectId, appId, entryId);
    refreshProject(projectId);

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function saveProposal(projectId: string, appId: string, entryId: string, body: ContextEntryChange): Promise<Result<ContextEntry>> {
  await requireOrg();

  try {
    const data = await v1.saveContextProposal(projectId, appId, entryId, body);
    refreshProject(projectId);

    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function discardProposal(projectId: string, appId: string, entryId: string): Promise<Result> {
  await requireOrg();

  try {
    await v1.discardContextProposal(projectId, appId, entryId);
    refreshProject(projectId);

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
