import { ApiOffline } from "@/components/api-offline";
import { v1 } from "@/lib/v1";
import { ContextPanel, ProposalsPanel } from "@/features/context";
import { loadApp } from "@/features/projects/load";

function one(raw: string | string[] | undefined): string {
  return (Array.isArray(raw) ? raw[0] : raw)?.trim() ?? "";
}

export default async function AppContextPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const query = await searchParams;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const q = one(query.q);
  const tag = one(query.tag);

  try {
    const [entries, proposals] = await Promise.all([
      v1.contextEntries(view.projectId, view.appId, { q, tag }),
      v1.contextProposals(view.projectId, view.appId),
    ]);

    return (
      <>
        <ProposalsPanel projectId={view.projectId} appId={view.appId} proposals={proposals} />
        <ContextPanel projectId={view.projectId} appId={view.appId} entries={entries} q={q} tag={tag} />
      </>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
