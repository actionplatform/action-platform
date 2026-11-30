import { Suspense } from "react";
import { Block, PanelSkeleton } from "@/components/ui/skeleton";
import { ciOf } from "@/lib/ci";
import { appPath } from "@/lib/app-routes";
import { protectionOf } from "@/lib/protection";
import { pullRequestsPage } from "@/lib/pull-requests";
import { SyncDevelopButton } from "@/features/activity";
import { v1 } from "@/lib/v1";
import { AppContextButton, CommitsCard, HealthCard, PendingChangesBanner, SourceCard, SummaryGrid } from "@/features/projects";
import { loadApp } from "@/features/projects/load";
import { BackMergeSlot, ChangeRunSlot, CurrentBranchSlot, OpenedSlot, ProtectionSlot } from "./overview-slots";

const OPEN_PULLS = 10;

export default async function OverviewPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const query = await searchParams;
  const opened = Array.isArray(query.opened) ? query.opened[0] : query.opened;
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;
  const base = appPath(view.projectId, view.appId, "");
  const settingsHref = appPath(view.projectId, view.appId, "settings");
  const ci = ciOf(view.projectId, view.appId, 1, 1, { refs: [view.branch], shas: [] }).catch(() => null);
  const pulls = pullRequestsPage(view.projectId, view.appId, 1, OPEN_PULLS, view.branch).then((p) => p.items).catch(() => []);
  const protection = protectionOf(view.projectId, view.appId);
  const runs = v1.changeRuns(view.projectId, view.appId, 1).catch(() => null);
  const backMerge = v1.backMerge(view.projectId, view.appId).catch(() => null);

  return (
    <>
      <div className="mb-4 flex justify-end"><AppContextButton projectId={view.projectId} appId={view.appId} /></div>
      <SummaryGrid view={view} />
      <PendingChangesBanner view={view} base={base} />
      <Suspense fallback={null}><ChangeRunSlot view={view} runs={runs} /></Suspense>
      <Suspense fallback={null}><BackMergeSlot row={backMerge} /></Suspense>
      {opened && <Suspense fallback={null}><OpenedSlot view={view} number={opened} pulls={pulls} /></Suspense>}
      <div className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)]">
        <div className="space-y-4">
          <Suspense fallback={<PanelSkeleton rows={3} />}>
            <CurrentBranchSlot view={view} ci={ci} pulls={pulls} newHref={appPath(view.projectId, view.appId, "pull-requests/new")} ciSettingsHref={appPath(view.projectId, view.appId, "settings?tab=ci")} />
          </Suspense>
          <HealthCard view={view} sync={view.can["app.release"] ? <SyncDevelopButton projectId={view.projectId} appId={view.appId} /> : null} footer={<Suspense fallback={<Block className="h-5 w-48" />}><ProtectionSlot protection={protection} settingsHref={settingsHref} /></Suspense>} />
          <CommitsCard commits={view.commits} repositoryUrl={view.repositoryUrl} />
        </div>
        <SourceCard view={view} base={base} />
      </div>
    </>
  );
}
