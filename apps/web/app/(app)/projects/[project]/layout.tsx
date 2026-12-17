import type { ReactNode } from "react";
import { ProjectScopeMarker } from "@/components/layout/scope";
import { projectById } from "@/lib/projects";
import { requireOrg } from "@/lib/session";

export default async function ProjectLayout({ params, children }: { params: Promise<{ project: string }>; children: ReactNode }) {
  const { project: projectId } = await params;
  const { org } = await requireOrg();
  const project = await projectById(org.id, projectId).catch(() => null);

  return (
    <>
      {project && <ProjectScopeMarker projectId={project.id} teamId={project.teamId} manage={!!project.permissions["project.manage"]} />}
      {children}
    </>
  );
}
