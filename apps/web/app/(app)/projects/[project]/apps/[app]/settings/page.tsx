import { api } from "@/lib/api";
import { ciHostsOf, ciOf } from "@/lib/ci";
import { protectionOf } from "@/lib/protection";
import { v1 } from "@/lib/v1";
import { requireOrg } from "@/lib/session";
import { PageTabs, pickTab } from "@/components/layout/page-tabs";
import { ConnectCi } from "@/features/ci";
import { ConfigurationPanels, RuntimeCard } from "@/features/configuration";
import { DangerZone, RepositoryPanel } from "@/features/projects";
import { loadApp } from "@/features/projects/load";
import { ProtectionPanel } from "@/features/protection";

const TABS = [{ id: "git", label: "Git" }, { id: "deploy", label: "Deploy" }, { id: "ci", label: "CI" }, { id: "danger", label: "Danger zone" }];

export default async function SettingsPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const tab = pickTab(TABS, (await searchParams).tab);
  const loaded = await loadApp(project, app);
  if (!loaded.ok) return null;
  const { view } = loaded;

  if (tab === "ci") {
    const [state, hosts] = await Promise.all([ciOf(view.projectId, view.appId), ciHostsOf()]);
    return (
      <>
        <PageTabs label="App settings" tabs={TABS} active={tab} />
        <ConnectCi projectId={view.projectId} appId={view.appId} state={state} hosts={hosts} sourceKind={view.sourceKind} backHref={`/projects/${view.projectId}/apps/${view.appId}/pipelines`} canEdit={!!view.can["app.configure"]} />
      </>
    );
  }

  if (tab === "deploy") {
    await requireOrg();
    const [matrix, targets, runs, scopes, runtime] = await Promise.all([
      api.matrix(),
      v1.deployTargets(view.projectId, view.appId),
      v1.changeRuns(view.projectId, view.appId, 1).catch(() => null),
      v1.scopes(view.projectId, view.appId).then((s) => s.items.map((i) => i.name)).catch(() => [] as string[]),
      v1.runtime(view.projectId, view.appId).catch(() => null),
    ]);
    const clouds = matrix.clouds.filter((c) => (c.types.length === 0 || c.types.includes(view.type ?? "")) && (c.languages.length === 0 || c.languages.includes(view.language ?? "")));
    return (
      <>
        <PageTabs label="App settings" tabs={TABS} active={tab} />
        {runtime && <div className="mb-4"><RuntimeCard projectId={view.projectId} appId={view.appId} can={view.can} view={runtime} defaultMode={runs?.default_mode ?? "manual"} /></div>}
        <ConfigurationPanels view={view} clouds={clouds.map((c) => ({ name: c.name, description: c.description, source: c.source }))} targets={targets} flow={{ defaultMode: runs?.default_mode ?? "manual", scopes }} />
      </>
    );
  }

  if (tab === "danger") {
    return (
      <>
        <PageTabs label="App settings" tabs={TABS} active={tab} />
        <DangerZone view={view} />
      </>
    );
  }

  await requireOrg();
  const protection = await protectionOf(view.projectId, view.appId);

  return (
    <>
      <PageTabs label="App settings" tabs={TABS} active={tab} />
      <div className="space-y-4">
        <RepositoryPanel view={view} hosts={loaded.hosts} currentHost={loaded.currentHost} />
        {protection && <ProtectionPanel projectId={view.projectId} appId={view.appId} initial={protection} canEdit={!!view.can["app.configure"]} canDisable={!!view.can["project.manage"]} />}
      </div>
    </>
  );
}
