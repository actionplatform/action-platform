"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export async function setService(projectId: string, appId: string, kind: string, on: boolean): Promise<Result<null>> {
  await requireOrg();

  try {
    if (on) await v1.enableService(projectId, appId, kind);
    else await v1.disableService(projectId, appId, kind);

    refreshProject(projectId);

    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
