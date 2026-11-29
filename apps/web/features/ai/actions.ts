"use server";

import { revalidatePath } from "next/cache";
import type { AiSettingsBody } from "@/lib/api/ai";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type AiSettingsRow, type AiTaskJobRow } from "@/lib/v1";

export async function saveAiSettings(body: AiSettingsBody): Promise<Result<AiSettingsRow>> {
  await requireOrg();
  try {
    const data = await v1.setAiSettings(body);
    revalidatePath("/settings");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function removeAiKey(): Promise<Result<AiSettingsRow>> {
  await requireOrg();
  try {
    const data = await v1.removeAiKey();
    revalidatePath("/settings");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function startAiTask(projectId: string, appId: string, task: string, params: Record<string, unknown> = {}): Promise<Result<{ job_id: string; task: string }>> {
  await requireOrg();
  try {
    return { ok: true, data: await v1.startAiTask(projectId, appId, task, params) };
  } catch (e) {
    return failed(e);
  }
}

export async function readAiTask(projectId: string, appId: string, jobId: string): Promise<Result<AiTaskJobRow>> {
  await requireOrg();
  try {
    return { ok: true, data: await v1.aiTaskJob(projectId, appId, jobId) };
  } catch (e) {
    return failed(e);
  }
}
