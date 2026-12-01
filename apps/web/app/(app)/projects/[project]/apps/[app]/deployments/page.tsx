import { v1 } from "@/lib/v1";
import { pageQuery } from "@/lib/page";
import { DeploymentsTable, HISTORY_KINDS, RollbackPrompts } from "@/features/deployments";
import { rollbackPairsOf, runRolloutsOf } from "@/features/deployments/load";
import { loadApp } from "@/features/projects/load";

export default async function DeploymentsPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const { page, per } = pageQuery(await searchParams);
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}`;
  const [jobs, rollouts, pairs] = await Promise.all([
    v1.jobsPage(view.registryId, HISTORY_KINDS, page, per).catch(() => ({ items: [], total: 0, page, per })),
    runRolloutsOf(view.projectId, view.appId),
    rollbackPairsOf(view.projectId, view.appId),
  ]);
  const canDeploy = !!view.can["app.release"] && !!view.repositoryUrl;
  return (
    <div className="flex flex-col gap-4">
      <DeploymentsTable page={jobs} projectId={view.projectId} appId={view.appId} registryId={view.registryId} canDeploy={canDeploy} base={base} newHref={`${base}/deployments/new`} rollouts={rollouts} />
      <RollbackPrompts projectId={view.projectId} appId={view.appId} pairs={pairs} />
    </div>
  );
}
