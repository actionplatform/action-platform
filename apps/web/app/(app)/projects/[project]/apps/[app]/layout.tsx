import type { ReactNode } from "react";
import { AppScopeMarker } from "@/components/layout/scope";
import { AppErrorState, AppHeader, NotInstalledBanner } from "@/features/projects";
import { loadApp } from "@/features/projects/load";
import { projectsOf } from "@/lib/projects";
import { requireOrg } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function AppLayout({ params, children }: { params: Promise<{ project: string; app: string }>; children: ReactNode }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return <AppErrorState name={loaded.name} projectId={loaded.projectId} reason={loaded.reason} />;

  const { view } = loaded;
  const { org } = await requireOrg();
  const moveTargets = (await projectsOf(org.id).catch(() => []))
    .filter((p) => p.id !== view.projectId && !p.tearingDown && p.permissions["project.manage"])
    .map((p) => ({ id: p.id, name: p.name, slug: p.slug }));
  return (
    <>
      <AppScopeMarker projectId={view.projectId} projectName={view.projectName} appId={view.appId} appName={view.name} />
      <AppHeader view={view} moveTargets={moveTargets} />
      {!view.installed && <NotInstalledBanner projectId={view.projectId} appId={view.appId} canInstall={!!view.can["project.manage"]} />}
      <div className="mt-6">{children}</div>
    </>
  );
}
