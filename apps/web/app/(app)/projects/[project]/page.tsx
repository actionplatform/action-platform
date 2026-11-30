import { GitPullRequestArrow, Plus, Settings } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ApiOffline } from "@/components/api-offline";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { api, type AppRow } from "@/lib/api";
import { appRowsOf, projectById } from "@/lib/projects";
import { pageQuery, paginate } from "@/lib/page";
import { requireOrg } from "@/lib/session";
import { AppsTable, LiveList, ProjectContextButton, ProjectOwner, ProjectTabs, filterApps, searchQuery } from "@/features/projects";
import { isAdmin } from "@/lib/permissions";

export default async function ProjectPage({ params, searchParams }: { params: Promise<{ project: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project: projectId } = await params;
  const search = await searchParams;
  const query = pageQuery(search, "apps");
  const q = searchQuery(search);
  const [{ session, org }, rows] = await Promise.all([
    requireOrg(),
    api.apps.list(projectId).then((list) => new Map(list.map((r) => [r.id, r])), (e: unknown) => e),
  ]);
  const project = await projectById(org.id, projectId);
  if (!project) notFound();
  if (!(rows instanceof Map)) return <ApiOffline error={rows} />;
  const manage = !!project.permissions["project.manage"];
  const listed = await appRowsOf(project.id);
  const matched = filterApps(listed, q, (a) => [a.name, rows.get(a.registry_id)?.url]);
  const shown = paginate(matched, query);
  const shownRows: Record<string, AppRow> = {};
  for (const a of shown.items) {
    const row = rows.get(a.registry_id);
    if (row) shownRows[a.registry_id] = row;
  }

  return (
    <>
      <ProjectTabs projectId={project.id} active="apps" />

      <PageHeader
        title={project.name}
        description={project.description || `Apps in ${project.name}.`}
        actions={<><ProjectContextButton projectId={project.id} /><Link href={`/projects/${project.id}/adoption`}><Button variant="outline"><GitPullRequestArrow className="size-4" /> Adoption</Button></Link>{manage && <Link href={`/projects/${project.id}/settings`}><Button variant="outline"><Settings className="size-4" /> Settings</Button></Link>}{manage && <Link href={`/projects/${project.id}/apps/new`}><Button><Plus className="size-4" /> New app</Button></Link>}</>}
      />

      <ProjectOwner projectId={project.id} team={project.teamId && project.teamName ? { id: project.teamId, name: project.teamName } : null} isAdmin={isAdmin(session.role)} />

      <LiveList tearing={listed.filter((a) => a.tearing_down).map((a) => a.id)} projectId={project.id} />

      <AppsTable
        projectId={project.id}
        apps={shown.items.map((a) => ({ id: a.id, name: a.name, registryId: a.registry_id, tearing: a.tearing_down }))}
        paging={{ total: matched.length, page: query.page, per: query.per }}
        rows={shownRows}
        manage={manage}
        query={q}
      />
    </>
  );
}
