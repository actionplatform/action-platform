"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type CalendarMonth, type FreezeRequest, type FreezeRow } from "@/lib/v1";

export async function loadCalendar(month: string, app: string | null): Promise<Result<CalendarMonth>> {
  await requireOrg();
  try {
    return { ok: true, data: await v1.calendar(month, app ?? undefined) };
  } catch (e) {
    return failed(e);
  }
}

export async function createFreeze(body: FreezeRequest): Promise<Result<FreezeRow>> {
  await requireOrg();
  try {
    const data = await v1.createFreeze(body);
    revalidatePath("/calendar");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function switchFreeze(id: string, enabled: boolean): Promise<Result<FreezeRow>> {
  await requireOrg();
  try {
    const data = await v1.changeFreeze(id, { enabled });
    revalidatePath("/calendar");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function setTimezone(timezone: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const data = await v1.setTimezone(timezone);
    revalidatePath("/", "layout");
    return { ok: true, data: data.timezone };
  } catch (e) {
    return failed(e);
  }
}
