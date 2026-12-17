"use server";

import type { AgentSettings } from "@/lib/api/agents";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export async function saveAgentSettings(projectId: string, settings: AgentSettings): Promise<Result<AgentSettings>> {
  await requireOrg();

  try {
    return { ok: true, data: await v1.saveAgentSettings(projectId, settings) };
  } catch (e) {
    return failed(e);
  }
}
