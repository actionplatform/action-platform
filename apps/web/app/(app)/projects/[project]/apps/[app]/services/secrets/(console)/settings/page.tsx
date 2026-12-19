import { loadApp } from "@/features/projects/load";
import { appServiceStates, SecretsSettings } from "@/features/services";
import { requireOrg } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function SecretsSettingsPage({ params }: { params: Promise<{ project: string; app: string }> }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const [states, { session }] = await Promise.all([appServiceStates(view.projectId, view.appId), requireOrg()]);
  const counts = states.ok ? states.states.find((s) => s.serviceId === "secrets")?.counts : undefined;

  return <SecretsSettings projectId={view.projectId} appId={view.appId} canConfigure={!!view.can["app.configure"]} canBackend={!!session.grants["connect.manage"]} secrets={counts?.secrets} scopes={counts?.scopes} />;
}
