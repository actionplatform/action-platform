"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import type { ConnectionCheck } from "./connection-status";

export async function savePluginOptions(slug: string, values: Record<string, unknown>): Promise<Result<null>> {
  const { session } = await requireOrg();
  if (!session.grants["connect.manage"]) return { ok: false, error: "Only connect.manage can change integrations." };
  const options: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(values)) {
    if (typeof value === "string") {
      const trimmed = value.trim();
      if (trimmed) options[key] = trimmed;
    } else if (value !== undefined && value !== null) {
      options[key] = value;
    }
  }
  try {
    await v1.setPluginOptions(slug, options);
    await v1.checkConnection(slug).catch(() => undefined);
    revalidatePath("/", "layout");
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function testPluginConnection(slug: string): Promise<Result<ConnectionCheck>> {
  const { session } = await requireOrg();
  if (!session.grants["org.manage"]) return { ok: false, error: "Only org.manage can test integrations." };
  try {
    const check = await v1.checkConnection(slug);
    revalidatePath("/", "layout");
    return { ok: true, data: { status: check.status ?? null, detail: check.detail ?? "", facts: check.facts ?? {}, checked_at: check.checked_at ?? null } };
  } catch (e) {
    return failed(e);
  }
}

export async function connectionFixPrompt(slug: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await v1.connectionFixPrompt(slug);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}
