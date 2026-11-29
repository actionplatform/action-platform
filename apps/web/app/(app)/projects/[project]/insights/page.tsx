import { notFound } from "next/navigation";
import { ApiOffline } from "@/components/api-offline";
import { insightsOf } from "@/lib/insights";
import { projectById } from "@/lib/projects";
import { requireOrg } from "@/lib/session";
import { ManagementView, managementTabOf, pageOf, PeriodPicker, periodOf } from "@/features/insights";
import { ProjectTabs } from "@/features/projects";

export default async function ProjectInsightsPage({ params, searchParams }: { params: Promise<{ project: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project: projectId } = await params;
  const query = await searchParams;
  const { org } = await requireOrg();
  const project = await projectById(org.id, projectId);
  if (!project) notFound();
  const tab = managementTabOf(query.tab);
  const period = periodOf(query.period);
  const base = `/projects/${project.id}/insights`;

  try {
    const data = await insightsOf("project", tab, period, pageOf(query.page), project.id);
    return (
      <>
        <ProjectTabs projectId={project.id} active={tab} />
        <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h1 className="text-[26px] font-semibold leading-8">{project.name}</h1>
          <PeriodPicker base={base} tab={tab} period={period} />
        </div>
        <ManagementView data={data} tab={tab} base={base} period={period} />
      </>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
