"use server";

import { failed, type Result } from "@/lib/result";
import { revalidatePath } from "next/cache";
import { refreshProject } from "@/lib/revalidate";
import { api, ApiError } from "@/lib/api";
import { requireOrg, requireSignedIn } from "@/lib/session";
import { appsOf } from "@/lib/projects";
import { v1 } from "@/lib/v1";
import { projectContext } from "./context-api";
import type { MoveOut, RemovalOut } from "@/lib/api/projects";

export async function appContextPrompt(projectId: string, appId: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await v1.appContextPrompt(projectId, appId);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}

export async function gitflowFixPrompt(projectId: string, registryId: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await api.apps.gitflowPrompt(projectId, registryId);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}

export type InstallReport = { ci: string; detected_ci: string[]; warnings: string[]; ci_snippet: string };
export type AddResult = { ok: true; appId: string; installed: string[] | null; report: InstallReport | null } | { ok: false; error: string; needsInstall?: boolean };


export async function addApp(projectId: string, url: string, install: { type: string; ci: string | null; language: string | null } | null = null): Promise<AddResult> {
  url = url.trim();
  if (!url) return { ok: false, error: "url is required" };
  await requireOrg();
  try {
    const app = await v1.addApp(projectId, url, install);
    revalidatePath(`/projects/${projectId}`);
    return { ok: true, appId: app.id, installed: app.installed ?? null, report: app.report ?? null };
  } catch (e) {
    if (e instanceof ApiError && e.code === "needs_install") return { ok: false, error: e.message, needsInstall: true };
    return failed(e);
  }
}


export async function removeApp(projectId: string, appId: string, repository = false, cloud = false): Promise<{ ok: true; job: string | null } | { ok: false; error: string }> {
  await requireOrg();
  let job: string | null = null;
  try {
    const r = await v1.deleteApp(projectId, appId, repository, cloud);
    job = r?.job ?? null;
  } catch (e) {
    return failed(e);
  }
  refreshProject(projectId);
  return { ok: true, job };
}


export async function syncApp(projectId: string, appId: string, registryId: string): Promise<{ ok: true } | { ok: false; error: string }> {
  await requireOrg();
  try {
    const queued = await api.apps.sync(projectId, registryId);
    const job = await settled(queued.job);
    if (!job) return { ok: false, error: `sync still running (job ${queued.job}): reload in a moment` };
    if (job.status === "failed") return { ok: false, error: job.error ?? "sync failed" };
    await v1.syncImports(projectId, appId).catch(() => null);
    refreshProject(projectId);
    return { ok: true };
  } catch (e) {
    return failed(e, "sync failed");
  }
}


async function settled(id: string, seconds = 60): Promise<{ status: string; error?: string | null } | null> {
  for (let waited = 0; waited < seconds; waited += 2) {
    const job = await v1.job(id);
    if (job.status === "done" || job.status === "failed") return job;
    await new Promise((done) => setTimeout(done, 2000));
  }
  return null;
}


export async function setAppHost(projectId: string, appId: string, sourceHostId: string | null): Promise<Result<{ sourceHostId: string | null }>> {
  await requireOrg();
  try {
    const out = await v1.setAppHost(projectId, appId, sourceHostId);
    refreshProject(projectId);
    return { ok: true, data: { sourceHostId: out.source_host_id ?? null } };
  } catch (e) {
    return failed(e);
  }
}

export async function contextPrompt(projectId: string): Promise<Result<string>> {
  await requireOrg();
  try {
    const { markdown } = await projectContext.prompt(projectId);
    return { ok: true, data: markdown };
  } catch (e) {
    return failed(e);
  }
}

export async function moveApp(appId: string, project: string): Promise<Result<MoveOut>> {
  await requireOrg();
  try {
    const out = await v1.moveApp(appId, project);
    revalidatePath("/projects", "layout");
    return { ok: true, data: out };
  } catch (e) {
    return failed(e);
  }
}

export async function moveApps(appIds: string[], project: string): Promise<Result<MoveOut>> {
  await requireOrg();
  try {
    const out = await v1.moveApps(appIds, project);
    revalidatePath("/projects", "layout");
    return { ok: true, data: out };
  } catch (e) {
    return failed(e);
  }
}

export async function appRemoval(projectId: string, appId: string): Promise<Result<RemovalOut>> {
  await requireOrg();
  try {
    return { ok: true, data: await v1.appRemoval(projectId, appId) };
  } catch (e) {
    return failed(e);
  }
}

export async function tearingDown(projectId: string | null): Promise<Result<string[]>> {
  const session = await requireSignedIn();
  try {
    if (!projectId) {
      return { ok: true, data: (await v1.projects(session.organization?.id ?? null)).filter((p) => p.tearing_down).map((p) => p.id) };
    }
    const apps = await appsOf(projectId);
    const tearing = await Promise.all(apps.map(async (a) => ((await v1.jobs(a.registryId, "destroy").catch(() => [])).some((j) => j.status === "queued" || j.status === "running") ? a.id : null)));
    return { ok: true, data: tearing.filter((id): id is string => id !== null) };
  } catch (e) {
    return failed(e);
  }
}

export async function archiveProject(projectId: string, archived: boolean): Promise<Result<null>> {
  await requireOrg();
  try {
    await v1.archiveProject(projectId, archived);
  } catch (e) {
    return failed(e);
  }
  revalidatePath("/projects", "layout");
  return { ok: true, data: null };
}

export async function archiveApp(projectId: string, appId: string, archived: boolean): Promise<Result<null>> {
  await requireOrg();
  try {
    await v1.archiveApp(projectId, appId, archived);
  } catch (e) {
    return failed(e);
  }
  refreshProject(projectId);
  return { ok: true, data: null };
}
