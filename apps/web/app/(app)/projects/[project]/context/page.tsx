import { notFound } from "next/navigation";
import { ApiOffline } from "@/components/api-offline";
import { projectById } from "@/lib/projects";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { ContextPanel } from "@/features/context";
import { ProjectTabs } from "@/features/projects";

function one(raw: string | string[] | undefined): string {
  return (Array.isArray(raw) ? raw[0] : raw)?.trim() ?? "";
}

export default async function ProjectContextPage({ params, searchParams }: { params: Promise<{ project: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project: projectId } = await params;
  const query = await searchParams;
  const { org } = await requireOrg();
  const project = await projectById(org.id, projectId);

  if (!project) notFound();

  const q = one(query.q);
  const tag = one(query.tag);

  try {
    const entries = await v1.contextEntries(project.id, null, { q, tag });

    return (
      <>
        <ProjectTabs projectId={project.id} active="context" />
        <ContextPanel projectId={project.id} appId={null} entries={entries} q={q} tag={tag} />
      </>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
