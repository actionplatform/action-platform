import { appBase } from "@/lib/app-routes";
import { appServiceStates, FlashNotice, isCategory, NO_FILTERS, ServiceCatalog, ServiceHeader, ServiceLayout, ServiceLoadError } from "@/features/services";
import { loadApp } from "@/features/projects/load";

export const dynamic = "force-dynamic";

const NOTICES: Record<string, string> = { disabled: "Secrets disabled." };

type Query = { q?: string | string[]; category?: string | string[]; notice?: string | string[] };

const first = (value: string | string[] | undefined): string => (Array.isArray(value) ? value[0] : value) ?? "";

export default async function ServicesPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Query> }) {
  const [{ project, app }, query] = await Promise.all([params, searchParams]);
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = appBase(view.projectId, view.appId);
  const states = await appServiceStates(view.projectId, view.appId);
  const category = first(query.category);
  const crumbs = [{ label: "Projects", href: "/projects" }, { label: view.projectName, href: `/projects/${view.projectId}` }, { label: view.name, href: base }, { label: "Services" }];

  return (
    <ServiceLayout>
      <ServiceHeader crumbs={crumbs} title="Services" description={`Manage services for ${view.name}.`} />
      <FlashNotice message={NOTICES[first(query.notice)] ?? null} />
      {states.ok ? (
        <ServiceCatalog states={states.states} base={base} initial={{ ...NO_FILTERS, query: first(query.q), category: isCategory(category) ? category : "" }} />
      ) : (
        <ServiceLoadError />
      )}
    </ServiceLayout>
  );
}
