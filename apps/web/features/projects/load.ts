import * as Sentry from "@sentry/nextjs";
import { type Grants } from "@/lib/permissions";
import { notFound } from "next/navigation";
import { cache } from "react";
import { api, ApiError, type Release, type Schemas } from "@/lib/api";
import { appById, preloadProject, projectById } from "@/lib/projects";

import { requireOrg } from "@/lib/session";
import { type AppView, toView } from "./model";

export type Host = { id: string; name: string; kind: string; defaultOwner: string | null };

export type Loaded =
  | { ok: true; view: AppView; hosts: Host[]; currentHost: string | null; releases: Release[] }
  | { ok: false; name: string; projectId: string; reason: string | null };

type Screen = { ok: true; data: Schemas["AppScreen"] } | { ok: false; error: unknown };

function screenOf(projectId: string, appId: string): Promise<Screen> {
  return api.apps.view(projectId, appId).then(
    (data): Screen => ({ ok: true, data }),
    (error: unknown): Screen => ({ ok: false, error }),
  );
}

function host(row: Schemas["HostRow"]): Host {
  return { id: row.id, name: row.name, kind: row.kind, defaultOwner: row.default_owner ?? null };
}

export const loadApp = cache(async (projectId: string, appId: string): Promise<Loaded> => {
  preloadProject(projectId);
  const screen = screenOf(projectId, appId);
  const { org } = await requireOrg();
  const project = await projectById(org.id, projectId);
  if (!project) notFound();
  const app = await appById(projectId, appId);
  if (!app) notFound();

  const found = await screen;
  if (!found.ok) {
    const e = found.error;
    if (e instanceof ApiError && e.status === 410) notFound();
    if (!(e instanceof ApiError && e.status < 500)) Sentry.captureException(e, { tags: { surface: "app-layout" }, extra: { projectId, appId } });
    return { ok: false, name: app.name, projectId, reason: e instanceof Error ? e.message : null };
  }

  const { detail, gitflow, branches, tags, releases, manifest, changes, hosts, rules } = found.data;
  const view = toView({ projectId, projectName: project.name, projectSlug: project.slug, orgSlug: org.slug, appId: app.id, appName: app.name, detail, health: gitflow, branches, tags, lastSyncedAt: app.lastSyncedAt, archived: app.archived || project.archived, manifest: manifest.content, manifestMirrored: manifest.mirrored ?? true, changes: detail.clean ? [] : changes.files, grants: project.permissions as Grants, rules: { kinds: rules.kinds, protected: rules.protected }, team: project.teamId ? { id: project.teamId, name: project.teamName ?? project.teamId } : null });
  return { ok: true, view, hosts: hosts.map(host), currentHost: app.sourceHostId, releases };
});
