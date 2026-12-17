"use server";

import { ApiError } from "@/lib/api";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type LiveLogPage, type LiveRunRow, type LiveSettingsRow } from "@/lib/v1";
import { loadSnapshot } from "./load";
import type { Snapshot, TaskRow } from "./model";

const RUNS_READ = 100;

export async function liveSnapshot(projectId: string | null): Promise<Result<Snapshot>> {
  await requireOrg();

  try {
    return { ok: true, data: await loadSnapshot(projectId) };
  } catch (e) {
    return failed(e);
  }
}

export async function liveTask(key: string): Promise<Result<TaskRow | null>> {
  await requireOrg();

  try {
    return { ok: true, data: await v1.liveTask(key) };
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return { ok: true, data: null };

    return failed(e);
  }
}

export async function liveTaskLogs(key: string, after: number): Promise<Result<LiveLogPage>> {
  await requireOrg();

  try {
    return { ok: true, data: await v1.liveTaskLogs(key, after) };
  } catch (e) {
    return failed(e);
  }
}

export async function liveRoutineRuns(key: string): Promise<Result<LiveRunRow[]>> {
  await requireOrg();

  try {
    return { ok: true, data: (await v1.liveRoutineRuns(key, RUNS_READ)).items };
  } catch (e) {
    return failed(e);
  }
}

export async function saveLiveSettings(projectId: string, settings: LiveSettingsRow): Promise<Result<LiveSettingsRow>> {
  await requireOrg();

  try {
    return { ok: true, data: await v1.saveLiveSettings(projectId, settings) };
  } catch (e) {
    return failed(e);
  }
}
