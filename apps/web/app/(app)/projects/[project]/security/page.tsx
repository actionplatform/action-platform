import { notFound } from "next/navigation";
import { ApiOffline } from "@/components/api-offline";
import { projectById } from "@/lib/projects";
import { pageQuery } from "@/lib/page";
import { requireOrg } from "@/lib/session";
import { aiFixStatus } from "@/features/ai-fix/load";
import { ProjectTabs } from "@/features/projects";
import { canAcceptRisk, canOpenFixPr, canScan, FILTERS, type Filter, SecurityView, security } from "@/features/security";

const ACCEPTED_SCAN = 100;

function filterOf(raw: string | string[] | undefined): Filter {
  const value = Array.isArray(raw) ? raw[0] : raw;
  return FILTERS.find((f) => f === value) ?? "all";
}

export default async function SecurityPage({ params, searchParams }: { params: Promise<{ project: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project: projectId } = await params;
  const query = await searchParams;
  const { page, per } = pageQuery(query);
  const filter = filterOf(query.filter);
  const { org } = await requireOrg();
  const project = await projectById(org.id, projectId);
  if (!project) notFound();

  try {
    const firstOfAll = filter === "all" && page === 1;
    const [report, apps, trend, ai, all] = await Promise.all([
      security.report(project.id, filter, page, per),
      security.apps(project.id),
      security.trend(project.id, 5),
      aiFixStatus(),
      firstOfAll ? null : security.report(project.id, "all", 1, ACCEPTED_SCAN),
    ]);
    const everything = all ?? (report.items.length === report.total ? report : await security.report(project.id, "all", 1, ACCEPTED_SCAN));

    return (
      <>
        <ProjectTabs projectId={project.id} active="security" />
        <SecurityView
          projectId={project.id}
          report={report}
          apps={apps.items}
          weeks={trend.weeks}
          accepted={everything.items.filter((f) => f.accepted_risk)}
          filter={filter}
          canScan={canScan(project.permissions)}
          canAccept={canAcceptRisk(project.permissions)}
          canOpenPr={canOpenFixPr(project.permissions)}
          aiFix={ai.available && canOpenFixPr(project.permissions)}
          aiFixUnavailable={!ai.available && canOpenFixPr(project.permissions) ? ai.reason : undefined}
        />
      </>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
