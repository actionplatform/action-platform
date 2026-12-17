import Link from "next/link";
import { notFound } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { projectById } from "@/lib/projects";
import { requireOrg } from "@/lib/session";
import { ownableTeams } from "@/lib/teams";
import { AgentVisibilityPanel } from "@/features/agents";
import { LiveSettingsPanel } from "@/features/live";
import { ProjectSettings } from "@/features/projects";
import { v1 } from "@/lib/v1";

export default async function ProjectSettingsPage({ params }: { params: Promise<{ project: string }> }) {
  const { project: projectId } = await params;
  const { session, org } = await requireOrg();
  const [project, owning] = await Promise.all([projectById(org.id, projectId), ownableTeams(org.id, session.role)]);
  if (!project || !project.permissions["project.manage"]) notFound();

  const canManage = project.permissions["project.manage"];
  const [live, agents] = canManage ? await Promise.all([v1.liveSettings(project.id).catch(() => null), v1.agentSettings(project.id).catch(() => null)]) : [null, null];

  return (
    <>
      <div className="mb-4 text-xs text-secondary">
        <Link href="/projects" className="hover:text-foreground">Projects</Link>
        {" / "}<Link href={`/projects/${project.id}`} className="hover:text-foreground">{project.name}</Link>
        {" / "}<span className="text-foreground">Settings</span>
      </div>
      <PageHeader title={`Settings · ${project.name}`} description="Who looks after this project, who sees its Live activity and agent sessions, and removing it." />
      <ProjectSettings project={{ id: project.id, name: project.name, teamId: project.teamId, apps: project.apps }} teamName={project.teamName} teams={owning.teams.map((t) => ({ id: t.id, name: t.name }))} anyTeam={owning.anyTeam} live={live && <LiveSettingsPanel project={{ id: project.id, name: project.name }} initial={live} canManage={canManage} />} agents={agents && <AgentVisibilityPanel project={{ id: project.id, name: project.name }} initial={agents} />} />
    </>
  );
}
