import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Panel, PanelBody } from "@/components/ui/panel";
import { ApiError, type DeployResult } from "@/lib/api";
import { appPath } from "@/lib/app-routes";
import { type CiDeployRun, type PipelineRunDetail, deployRunsOf, pipelineRunOf } from "@/lib/ci";
import { v1 } from "@/lib/v1";
import { RunView } from "@/features/ci";
import { WaitingForApproval } from "@/features/approvals";
import { DeploymentView, approvalOf, tearsDown } from "@/features/deployments";
import { failedOf, rolloutsOf } from "@/features/deployments/load";
import { loadApp } from "@/features/projects/load";

type Found = { run: CiDeployRun; detail: PipelineRunDetail | null; error: string | null };

async function ciRunsOf(projectId: string, appId: string, job: Awaited<ReturnType<typeof v1.job>>): Promise<{ runs: Found[]; error: string | null }> {
  const rows = Array.isArray(job.result) ? (job.result as DeployResult[]) : [];
  const version = rows[0]?.version || job.version;
  if (job.kind !== "deploy" || job.dry_run || !version) return { runs: [], error: null };
  try {
    const runs = await deployRunsOf(projectId, appId, { stage: job.stage ?? null, version, since: job.started_at ?? job.created_at, until: job.finished_at ?? null, urls: rows.map((r) => r.url).filter((u): u is string => !!u) });
    return {
      runs: await Promise.all(runs.map(async (run) => {
        try {
          return { run, detail: await pipelineRunOf(projectId, appId, run.run.job, run.run.number), error: null };
        } catch (e) {
          return { run, detail: null, error: e instanceof ApiError ? e.message : "The CI did not answer." };
        }
      })),
      error: null,
    };
  } catch (e) {
    return { runs: [], error: e instanceof ApiError ? e.message : "The CI did not answer." };
  }
}

async function approvalBanner(id: string | null, appId: string) {
  if (!id) return null;
  const found = await v1.approval(id).catch(() => null);
  if (!found || found.app?.id !== appId) return null;
  return <WaitingForApproval id={found.id} approval={found} />;
}

export default async function DeploymentPage({ params, searchParams }: { params: Promise<{ project: string; app: string; id: string }>; searchParams: Promise<{ approval?: string | string[] }> }) {
  const [{ project, app, id }, query] = await Promise.all([params, searchParams]);
  const [loaded, job] = await Promise.all([
    loadApp(project, app),
    v1.job(decodeURIComponent(id)).catch((e) => {
      if (e instanceof ApiError && e.status === 404) notFound();
      throw e;
    }),
  ]);
  if (!loaded.ok) return null;
  const { view } = loaded;
  if (job.app_id !== view.appId || (job.kind !== "deploy" && !tearsDown(job))) notFound();
  const base = appPath(view.projectId, view.appId, "");
  const [ci, rollouts, failed, approval] = await Promise.all([ciRunsOf(view.projectId, view.appId, job), rolloutsOf(view.projectId, view.appId, job.id), failedOf(view.projectId, view.appId, job.id), approvalBanner(approvalOf(job, query.approval), view.appId)]);
  return (
    <div className="space-y-4">
      <Link href={appPath(view.projectId, view.appId, "deployments")} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Deployments</Link>
      <DeploymentView job={job} base={base} projectId={view.projectId} appId={view.appId} rollouts={rollouts} failed={failed} registryId={view.registryId} canDeploy={!!view.can["app.release"] && !!view.repositoryUrl} approval={approval}>
        {ci.error && <Panel><PanelBody className="text-[13px] text-secondary">CI run: {ci.error}</PanelBody></Panel>}
        {ci.runs.map(({ run, detail, error }) => (
          <section key={`${run.run.job}#${run.run.number}`} aria-label={`CI run of ${run.target}`} className="space-y-2">
            <h2 className="text-sm font-semibold">CI run of {run.target}</h2>
            {detail ? (
              <RunView projectId={view.projectId} appId={view.appId} base={base} repositoryUrl={view.repositoryUrl ?? null} detail={detail} tab={detail.supports.log ? "log" : "details"} embedded />
            ) : (
              <Panel><PanelBody className="text-[13px] text-secondary">{error}</PanelBody></Panel>
            )}
          </section>
        ))}
      </DeploymentView>
    </div>
  );
}
