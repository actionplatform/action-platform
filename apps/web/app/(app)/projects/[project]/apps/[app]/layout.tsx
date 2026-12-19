import type { ReactNode } from "react";
import { AppScopeMarker } from "@/components/layout/scope";
import { AppContent, AppErrorState, AppHeader, AppHeaderSlot, NotInstalledBanner } from "@/features/projects";
import { loadApp } from "@/features/projects/load";
import { type Project, projectsOf } from "@/lib/projects";
import { requireOrg } from "@/lib/session";

export const dynamic = "force-dynamic";

async function projectsInOrg(): Promise<Project[]> {
  const { org } = await requireOrg();
  return projectsOf(org.id).catch(() => []);
}

export default async function AppLayout({ params, children }: { params: Promise<{ project: string; app: string }>; children: ReactNode }) {
  const { project, app } = await params;
  const [loaded, projects] = await Promise.all([loadApp(project, app), projectsInOrg()]);

  if (!loaded.ok) return <AppErrorState name={loaded.name} projectId={loaded.projectId} reason={loaded.reason} />;

  const { view } = loaded;
  const moveTargets = projects
    .filter((p) => p.id !== view.projectId && !p.tearingDown && p.permissions["project.manage"])
    .map((p) => ({ id: p.id, name: p.name, slug: p.slug }));
  return (
    <>
      <AppScopeMarker projectId={view.projectId} projectName={view.projectName} appId={view.appId} appName={view.name} />
      <AppHeaderSlot projectId={view.projectId} appId={view.appId}><AppHeader view={view} moveTargets={moveTargets} /></AppHeaderSlot>
      {!view.installed && <NotInstalledBanner projectId={view.projectId} appId={view.appId} canInstall={!!view.can["project.manage"]} />}
      <AppContent projectId={view.projectId} appId={view.appId}>{children}</AppContent>
    </>
  );
}
