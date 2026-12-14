import { headers } from "next/headers";
import { PageTabs, type PageTab, pickTab } from "@/components/layout/page-tabs";
import { loadApp } from "@/features/projects/load";
import { AccessLogTable, SecretsTable, ServicesPanel, TokensTable } from "@/features/secrets";
import { appSecrets } from "@/features/secrets/load";
import { publicOrigin } from "@/lib/origin";

export const dynamic = "force-dynamic";

export default async function ServicesPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<{ tab?: string | string[]; saved?: string; v?: string }> }) {
  const [{ project, app }, { tab, saved, v }] = await Promise.all([params, searchParams]);
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const canView = !!view.can["secrets.view"];
  const canAudit = !!view.can["secrets.audit"];
  const data = await appSecrets(view.projectId, view.appId, canAudit);
  const secretsOn = canView && data.services.items.some((s) => s.kind === "secrets");
  const tabs: PageTab[] = [
    { id: "secrets", label: "Secrets" },
    { id: "tokens", label: "Runtime tokens" },
    ...(canAudit ? [{ id: "log", label: "Access log" }] : []),
  ];
  const active = pickTab(tabs, tab);
  const shared = { projectId: view.projectId, appId: view.appId };
  const notice = saved ? `${saved} saved${v ? ` as v${v}` : ""}.` : null;

  return (
    <>
      <ServicesPanel projectId={view.projectId} appId={view.appId} services={data.services} canConfigure={!!view.can["app.configure"]} />
      {secretsOn && (
        <>
          <PageTabs label="Secrets" tabs={tabs} active={active} />
          {active === "secrets" && <SecretsTable {...shared} canWrite={!!view.can["secrets.write"]} canDelete={!!view.can["secrets.delete"]} secrets={data.secrets} saved={notice} />}
          {active === "tokens" && <TokensTable {...shared} canManage={!!view.can["secrets.token"]} scopes={data.scopes} tokens={data.tokens} apiUrl={publicOrigin(await headers())} />}
          {active === "log" && <AccessLogTable rows={data.log} />}
        </>
      )}
    </>
  );
}
