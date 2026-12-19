import type { ReactNode } from "react";
import { loadApp } from "@/features/projects/load";
import { appScopeNames, appServiceStates, SecretsLayout } from "@/features/services";
import { requireOrg } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function SecretsConsoleLayout({ params, children }: { params: Promise<{ project: string; app: string }>; children: ReactNode }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const [states, scopes, { session }] = await Promise.all([appServiceStates(view.projectId, view.appId), appScopeNames(view.projectId, view.appId), requireOrg()]);
  const count = states.ok ? states.states.find((s) => s.serviceId === "secrets")?.counts?.secrets : undefined;
  const access = {
    write: !!view.can["secrets.write"],
    token: !!view.can["secrets.token"],
    audit: !!view.can["secrets.audit"],
    backend: !!session.grants["connect.manage"],
    hasScopes: scopes.length > 0,
  };

  return <SecretsLayout projectId={view.projectId} projectName={view.projectName} appId={view.appId} appName={view.name} count={count} access={access}>{children}</SecretsLayout>;
}
