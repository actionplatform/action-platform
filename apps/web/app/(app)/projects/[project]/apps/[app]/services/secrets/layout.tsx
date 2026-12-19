import type { ReactNode } from "react";
import { loadApp } from "@/features/projects/load";
import { appServiceStates, ServiceHeader, ServiceLayout, ServiceLoadError, ServiceNoAccess, SecretsSetup } from "@/features/services";
import { appBase } from "@/lib/app-routes";

export const dynamic = "force-dynamic";

export default async function SecretsRouteLayout({ params, children }: { params: Promise<{ project: string; app: string }>; children: ReactNode }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = appBase(view.projectId, view.appId);
  const crumbs = [{ label: "Projects", href: "/projects" }, { label: view.projectName, href: `/projects/${view.projectId}` }, { label: view.name, href: base }, { label: "Services", href: `${base}/services` }, { label: "Secrets" }];
  const states = await appServiceStates(view.projectId, view.appId);

  if (!states.ok) {
    return (
      <ServiceLayout>
        <ServiceHeader crumbs={crumbs} title="Secrets" />
        <ServiceLoadError />
      </ServiceLayout>
    );
  }

  if (!states.states.find((s) => s.serviceId === "secrets")?.enabled) {
    return <SecretsSetup projectId={view.projectId} projectName={view.projectName} appId={view.appId} appName={view.name} canConfigure={!!view.can["app.configure"]} />;
  }

  if (!view.can["secrets.view"]) {
    return (
      <ServiceLayout>
        <ServiceHeader crumbs={crumbs} title="Secrets" />
        <ServiceNoAccess text="Only someone with secrets.view can open Secrets for this app." />
      </ServiceLayout>
    );
  }

  return <>{children}</>;
}
