"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { canAcceptRisk, canScan } from "./access";
import { security } from "./api";
import type { Filter, RiskInput } from "./types";

export async function scanProject(projectId: string): Promise<Result> {
  const { session } = await requireOrg();
  if (!canScan(session.grants)) return { ok: false, error: "You do not have permission to scan this project." };
  try {
    await security.scan(projectId);
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function fixPrompt(projectId: string, filter: Filter, vuln?: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await security.prompt(projectId, filter, vuln);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}

export async function acceptRisk(projectId: string, input: RiskInput): Promise<Result> {
  const { session } = await requireOrg();
  if (!canAcceptRisk(session.grants)) return { ok: false, error: "You do not have permission to accept a risk." };
  if (!input.reason.trim() || !input.until) return { ok: false, error: "Give a reason and an end date." };
  try {
    await security.accept(projectId, { ...input, reason: input.reason.trim() });
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
