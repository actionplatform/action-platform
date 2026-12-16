import { type Grants } from "@/lib/permissions";
import { PageHeader } from "@/components/layout/page";
import { api, type Matrix } from "@/lib/api";
import { appsOf, projectsOf } from "@/lib/projects";
import { ownableTeams } from "@/lib/teams";

import { requireOrg } from "@/lib/session";
import { templateSourcesOf } from "@/lib/template-sources";
import { type SourceRow, TemplateSources } from "@/features/templates";
import { TemplatesCatalog } from "@/features/templates";
import { TemplatesErrorState } from "@/features/templates";
import { canApplyOverlay } from "@/features/templates";
import { v1 } from "@/lib/v1";

export const dynamic = "force-dynamic";

export default async function TemplatesPage() {
  const { session, org } = await requireOrg();
  const grants = session.grants as Grants;

  const rows = await templateSourcesOf(org.id);
  let matrix: Matrix | null = null;
  try {
    matrix = await api.matrix();
  } catch {}

  if (!matrix) {
    return (
      <>
        <PageHeader title="Templates" description="Start faster with production-ready foundations for apps, libraries, documentation and plugins, with a cloud overlay when they deploy." />
        <TemplatesErrorState />
      </>
    );
  }

  const projects = await projectsOf(org.id);
  const owning = await ownableTeams(org.id, session.role);
  const canCreate = projects.some((p) => p.permissions["project.manage"]) || owning.teams.length > 0;
  const guardedOf = async (projectId: string, appId: string) => (await v1.deployTargets(projectId, appId).catch(() => null))?.guarded_scopes ?? ["unknown"];
  const appTargets = async (p: (typeof projects)[number]) => {
    const apps = await appsOf(p.id);
    const allowed = await Promise.all(apps.map(async (a) => canApplyOverlay(p.permissions, p.permissions["app.release"] ? [] : await guardedOf(p.id, a.id))));
    return apps.filter((_, i) => allowed[i]).map((a) => ({ id: a.id, projectId: p.id, registryId: a.registryId, name: a.name, project: p.name }));
  };
  const targets = (await Promise.all(projects.filter((p) => p.permissions["app.configure"]).map(appTargets))).flat();

  const ids = new Map(rows.map((r) => [r.name, r.id]));
  const sources: SourceRow[] = matrix.sources.map((s) => ({ id: ids.get(s.name) ?? null, name: s.name, url: s.url, ref: s.ref, ok: s.ok, error: s.error ?? null, projects: s.projects, clouds: s.clouds, services: s.services, official: s.name === "official" }));

  return <TemplatesCatalog matrix={matrix} targets={targets} canCreate={canCreate} sources={<TemplateSources sources={sources} canManage={!!grants["org.manage"]} />} />;
}
