"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { requireOrg } from "@/lib/session";
import { canAcceptRisk, canScan } from "./access";
import { security } from "./api";
import type { RiskInput } from "./types";

export async function scanProject(projectId: string): Promise<Result> {
  const { session } = await requireOrg();
  if (!canScan(session.role)) return { ok: false, error: "Scanning needs the developer role or higher." };
  try {
    await security.scan(projectId);
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function acceptRisk(projectId: string, input: RiskInput): Promise<Result> {
  const { session } = await requireOrg();
  if (!canAcceptRisk(session.role)) return { ok: false, error: "Accepting a risk needs the admin role." };
  if (!input.reason.trim() || !input.until) return { ok: false, error: "Give a reason and an end date." };
  try {
    await security.accept(projectId, { ...input, reason: input.reason.trim() });
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
