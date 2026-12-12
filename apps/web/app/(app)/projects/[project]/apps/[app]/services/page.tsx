import { headers } from "next/headers";
import { PageTabs, type PageTab, pickTab } from "@/components/layout/page-tabs";
import { loadApp } from "@/features/projects/load";
import { AccessLogTable, SecretsTable, ServicesPanel, TokensTable } from "@/features/secrets";
import { appSecrets } from "@/features/secrets/load";
import { publicOrigin } from "@/lib/origin";

export const dynamic = "force-dynamic";

export default async function ServicesPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<{ tab?: string | string[] }> }) {
  const [{ project, app }, { tab }] = await Promise.all([params, searchParams]);
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const canManage = !!view.can["secrets.manage"];
  const data = await appSecrets(view.projectId, view.appId, canManage);
  const secretsOn = data.services.items.some((s) => s.kind === "secrets");
  const tabs: PageTab[] = [
    { id: "secrets", label: "Secrets" },
    { id: "tokens", label: "Runtime tokens" },
    ...(canManage ? [{ id: "log", label: "Access log" }] : []),
  ];
  const active = pickTab(tabs, tab);
  const shared = { projectId: view.projectId, appId: view.appId, scopes: data.scopes, canManage };

  return (
    <>
      <ServicesPanel projectId={view.projectId} appId={view.appId} services={data.services} canConfigure={!!view.can["app.configure"]} />
      {secretsOn && (
        <>
          <PageTabs label="Secrets" tabs={tabs} active={active} />
          {active === "secrets" && <SecretsTable {...shared} secrets={data.secrets} />}
          {active === "tokens" && <TokensTable {...shared} tokens={data.tokens} apiUrl={publicOrigin(await headers())} />}
          {active === "log" && <AccessLogTable rows={data.log} />}
        </>
      )}
    </>
  );
}
