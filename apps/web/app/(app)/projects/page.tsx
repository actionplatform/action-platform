import { Download } from "lucide-react";
import Link from "next/link";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { projectsOf } from "@/lib/projects";


import { requireOrg } from "@/lib/session";
import { myTeamsOf } from "@/lib/orgs";
import { isAdmin } from "@/lib/permissions";
import { ownableTeams } from "@/lib/teams";
import { LiveList } from "@/features/projects";
import { NewProjectForm } from "@/features/projects";
import { ProjectsView } from "@/features/projects";

const SHOWN = ["exclude", "include", "only"] as const;

export default async function ProjectsPage({ searchParams }: { searchParams: Promise<{ archived?: string }> }) {
  const { archived } = await searchParams;
  const shown = SHOWN.find((s) => s === archived) ?? "exclude";
  const { session, org } = await requireOrg();
  const [projects, owning, mine] = await Promise.all([projectsOf(org.id, shown), ownableTeams(org.id, session.role), myTeamsOf()]);
  const canCreate = owning.teams.length > 0 || owning.anyTeam;
  const inNoTeam = !isAdmin(session.role) && mine.length === 0;
  const canImport = isAdmin(session.role);

  return (
    <>
      <PageHeader title="Projects" description="Manage your projects and the apps that ship together." shortDescription="Manage the apps you ship." actions={canCreate ? <div className={canImport ? "grid grid-cols-1 gap-2 min-[340px]:grid-cols-[1fr_1.25fr] md:flex md:items-center" : "md:flex md:items-center"}>{canImport && <Link href="/import" className="min-w-0"><Button size="lg" variant="outline" className="h-12 w-full whitespace-nowrap md:h-[42px] md:w-auto"><Download className="size-4" strokeWidth={2} /> Import</Button></Link>}<NewProjectForm teams={owning.teams.map((t) => ({ id: t.id, name: t.name }))} anyTeam={owning.anyTeam} /></div> : undefined} />
      <LiveList tearing={projects.filter((p) => p.tearingDown).map((p) => p.id)} />
      <ProjectsView
        projects={projects.map((p) => ({ id: p.id, name: p.name, slug: p.slug, description: p.description, apps: p.apps, appList: p.appList, teamId: p.teamId, teamName: p.teamName, updatedAt: p.updatedAt, tearingDown: p.tearingDown, archived: p.archived, canManage: !!p.permissions["project.manage"] }))}
        teams={owning.teams.map((t) => ({ id: t.id, name: t.name }))}
        anyTeam={owning.anyTeam}
        canCreate={canCreate}
        inNoTeam={inNoTeam}
        shown={shown}
      />
    </>
  );
}
