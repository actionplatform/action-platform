"use server";

import { revalidatePath } from "next/cache";
import type { AiSettingsBody } from "@/lib/api/ai";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type AiSettingsRow } from "@/lib/v1";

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
