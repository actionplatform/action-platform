import { headers } from "next/headers";
import { loadApp } from "@/features/projects/load";
import { appScopeNames, appTokenRows, ServiceLoadError, TokensTable } from "@/features/services";
import { publicOrigin } from "@/lib/origin";

export const dynamic = "force-dynamic";

export default async function RuntimeTokensPage({ params }: { params: Promise<{ project: string; app: string }> }) {
  const { project, app } = await params;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const [tokens, scopes, origin] = await Promise.all([appTokenRows(view.projectId, view.appId), appScopeNames(view.projectId, view.appId), headers().then(publicOrigin)]);

  if (!tokens.ok) return <ServiceLoadError message="The runtime tokens could not be loaded." />;

  return <TokensTable projectId={view.projectId} appId={view.appId} canManage={!!view.can["secrets.token"]} scopes={scopes} tokens={tokens.data} apiUrl={origin} />;
}
