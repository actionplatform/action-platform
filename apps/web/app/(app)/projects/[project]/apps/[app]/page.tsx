import { Suspense } from "react";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { ciOf } from "@/lib/ci";
import { appPath } from "@/lib/app-routes";
import type { DashboardEvent } from "@/lib/insights";
import { protectionOf } from "@/lib/protection";
import { pullRequestsPage } from "@/lib/pull-requests";
import { SyncDevelopButton } from "@/features/activity";
import { requireOrg } from "@/lib/session";
import { teamById } from "@/lib/teams";
import { v1 } from "@/lib/v1";
import { ACTIVITY_SHOWN, AppContextButton, DependenciesPanel, HealthCard, OperationalLinksPanel, OverviewColumns, OwnershipPanel, PendingChangesBanner, SourceCard, SummaryGrid } from "@/features/projects";
import { loadApp } from "@/features/projects/load";
import { ActivitySlot, BackMergeSlot, ChangeRunSlot, CurrentBranchSlot, LiveHealthSlot, OpenedSlot, ReadinessSlot } from "./overview-slots";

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
  const events = Promise.all(["deployment", "release"].map((kind) => v1.appActivity(view.projectId, view.appId, kind, ACTIVITY_SHOWN).then((a): DashboardEvent[] => a.events))).catch(() => null);
  const policy = v1.approvalPolicies(view.projectId).catch(() => null);
  const freezes = v1.freezes().catch(() => null);
  const scopeHealth = v1.scopeHealth(view.projectId, view.appId).then((h) => h.items).catch(() => null);
  const { session, org } = await requireOrg();
  const owner = view.team ? await teamById(org.id, view.team.id).catch(() => null) : null;

  return (
    <>
      <div className="mb-4 flex justify-end"><AppContextButton projectId={view.projectId} appId={view.appId} /></div>
      <SummaryGrid view={view} />
      <PendingChangesBanner view={view} base={base} />
      <Suspense fallback={null}><ChangeRunSlot view={view} runs={runs} /></Suspense>
      <Suspense fallback={null}><BackMergeSlot row={backMerge} /></Suspense>
      {opened && <Suspense fallback={null}><OpenedSlot view={view} number={opened} pulls={pulls} /></Suspense>}
      <OverviewColumns
        health={<HealthCard view={view} sync={view.can["app.release"] ? <SyncDevelopButton projectId={view.projectId} appId={view.appId} /> : null} />}
        branch={
          <Suspense fallback={<PanelSkeleton rows={3} />}>
            <CurrentBranchSlot view={view} ci={ci} pulls={pulls} newHref={appPath(view.projectId, view.appId, "pull-requests/new")} ciSettingsHref={appPath(view.projectId, view.appId, "settings?tab=ci")} />
          </Suspense>
        }
        scopes={<Suspense fallback={<PanelSkeleton rows={2} />}><LiveHealthSlot rows={scopeHealth} base={base} /></Suspense>}
        activity={<Suspense fallback={<PanelSkeleton rows={3} />}><ActivitySlot events={events} base={base} /></Suspense>}
        side={
          <>
            <Suspense fallback={<PanelSkeleton rows={3} />}><ReadinessSlot view={view} protection={protection} policy={policy} freezes={freezes} settingsHref={settingsHref} /></Suspense>
            <OwnershipPanel team={view.team ? { ...view.team, oncall: owner?.oncall, supportName: owner?.supportName, supportUrl: owner?.supportUrl } : null} settingsHref={`/projects/${view.projectId}/settings`} canAssign={!!view.can["project.manage"]} canEditTeam={!!session.grants["org.manage"]} />
            <OperationalLinksPanel links={view.links} settingsHref={settingsHref} canEdit={!!view.can["app.configure"]} />
            <DependenciesPanel dependencies={view.dependencies} />
            <SourceCard view={view} base={base} />
          </>
        }
      />
    </>
  );
}
