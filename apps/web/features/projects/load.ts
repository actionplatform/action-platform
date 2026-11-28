import * as Sentry from "@sentry/nextjs";
import { type Grants } from "@/lib/permissions";
import { notFound } from "next/navigation";
import { cache } from "react";
import { api, ApiError, type Release } from "@/lib/api";
import { appById, projectById } from "@/lib/projects";

import { requireOrg } from "@/lib/session";
import { hostsOf } from "@/lib/source-hosts";
import { type AppView, toView } from "./model";

export type Host = { id: string; name: string; kind: string; defaultOwner: string | null };

export type Loaded =
  | { ok: true; view: AppView; hosts: Host[]; currentHost: string | null; releases: Release[] }
  | { ok: false; name: string; projectId: string; reason: string | null };

export const loadApp = cache(async (projectId: string, appId: string): Promise<Loaded> => {
  const { session, org } = await requireOrg();
  const project = await projectById(org.id, projectId);
  if (!project) notFound();
  const app = await appById(projectId, appId);
  if (!app) notFound();

  try {
    const [detail, health, commits, branches, tags, hosts, releases, manifest, rules] = await Promise.all([
      api.apps.get(projectId, app.registryId),
      api.apps.gitflow(projectId, app.registryId),
      api.apps.commits(projectId, app.registryId, 50),
      api.apps.branches(projectId, app.registryId),
      api.apps.tags(projectId, app.registryId),
      hostsOf(org.id),
      api.apps.releases(projectId, app.registryId),
      api.apps.manifest(projectId, app.registryId),
      api.gitflowRules(),
    ]);
    const changes = detail.clean ? [] : (await api.apps.changes(projectId, app.registryId).catch(() => ({ files: [] as string[] }))).files;
    const view = toView({ projectId, projectName: project.name, projectSlug: project.slug, orgSlug: org.slug, appId: app.id, appName: app.name, detail, health, commits, branches, tags, lastSyncedAt: app.lastSyncedAt, manifest: manifest.content, manifestMirrored: manifest.mirrored ?? true, changes, grants: session.grants as Grants, rules: { kinds: rules.kinds, protected: rules.protected } });
    return { ok: true, view, hosts: hosts.map((h) => ({ id: h.id, name: h.name, kind: h.kind, defaultOwner: h.defaultOwner })), currentHost: app.sourceHostId, releases };
  } catch (e) {
    if (e instanceof ApiError && e.status === 410) notFound();
    if (!(e instanceof ApiError && e.status < 500)) Sentry.captureException(e, { tags: { surface: "app-layout" }, extra: { projectId, appId } });
    return { ok: false, name: app.name, projectId, reason: e instanceof Error ? e.message : null };
  }
});
