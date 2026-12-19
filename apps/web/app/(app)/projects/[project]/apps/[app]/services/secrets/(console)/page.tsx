import { loadApp } from "@/features/projects/load";
import { appSecretRows, FlashNotice, SecretsTable, ServiceLoadError } from "@/features/services";

export const dynamic = "force-dynamic";

type Query = { saved?: string | string[]; v?: string | string[]; notice?: string | string[] };

const first = (value: string | string[] | undefined): string => (Array.isArray(value) ? value[0] : value) ?? "";

export default async function SecretsPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Query> }) {
  const [{ project, app }, query] = await Promise.all([params, searchParams]);
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const rows = await appSecretRows(view.projectId, view.appId);
  const saved = first(query.saved);
  const version = first(query.v);
  const notice = saved ? `${saved} saved${version ? ` as v${version}` : ""}.` : null;

  return (
    <>
      <FlashNotice message={first(query.notice) === "enabled" ? "Secrets enabled." : null} />
      {rows.ok ? <SecretsTable projectId={view.projectId} appId={view.appId} canWrite={!!view.can["secrets.write"]} canDelete={!!view.can["secrets.delete"]} secrets={rows.data} saved={notice} /> : <ServiceLoadError message="The secrets could not be loaded." />}
    </>
  );
}
