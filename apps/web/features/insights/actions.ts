"use server";

import type { ActiveDeployment } from "@/lib/insights";
import { failed, type Result } from "@/lib/result";
import { requireSignedIn } from "@/lib/session";
import { v1 } from "@/lib/v1";

export async function inProgress(): Promise<Result<ActiveDeployment[]>> {
  await requireSignedIn();
  try {
    return { ok: true, data: await v1.dashboardInProgress() };
  } catch (e) {
    return failed(e);
  }
}
