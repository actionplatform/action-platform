"use server";

import { failed, type Result } from "@/lib/result";
import { refreshProject } from "@/lib/revalidate";
import { projectGrants } from "@/lib/projects";
import { requireOrg, requireSignedIn } from "@/lib/session";
import { canAcceptRisk, canOpenFixPr, canScan } from "./access";
import { security } from "./api";
import type { Filter, FixJob, FixQueued, RiskInput, ScanState } from "./types";

export async function scanProject(projectId: string): Promise<Result> {
  await requireOrg();
  if (!canScan(await projectGrants(projectId))) return { ok: false, error: "You do not have permission to scan this project." };
  try {
    await security.scan(projectId);
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function scanState(projectId: string): Promise<Result<ScanState>> {
  await requireSignedIn();
  try {
    return { ok: true, data: await security.scanState(projectId) };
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
  await requireOrg();
  if (!canAcceptRisk(await projectGrants(projectId))) return { ok: false, error: "You do not have permission to accept a risk." };
  if (!input.reason.trim() || !input.until) return { ok: false, error: "Give a reason and an end date." };
  try {
    await security.accept(projectId, { ...input, reason: input.reason.trim() });
    refreshProject(projectId);
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}

export async function openFixPr(projectId: string, appId: string): Promise<Result<FixQueued>> {
  await requireOrg();
  if (!canOpenFixPr(await projectGrants(projectId))) return { ok: false, error: "You do not have permission to open a pull request." };
  try {
    return { ok: true, data: await security.openFix(projectId, appId) };
  } catch (e) {
    return failed(e);
  }
}

export async function fixJob(projectId: string, jobId: string): Promise<Result<FixJob>> {
  await requireOrg();
  try {
    const job = await security.job(jobId);
    const result = (job.result ?? {}) as { pull_request?: FixJob["pull_request"]; skipped?: string; left?: FixJob["left"] };
    if (result.pull_request) refreshProject(projectId);
    return { ok: true, data: { status: job.status, error: job.error ?? null, pull_request: result.pull_request ?? null, skipped: result.skipped ?? null, left: result.left ?? [] } };
  } catch (e) {
    return failed(e);
  }
}
