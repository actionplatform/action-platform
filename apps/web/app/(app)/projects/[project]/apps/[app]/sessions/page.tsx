import { ApiOffline } from "@/components/api-offline";
import { v1 } from "@/lib/v1";
import { ACTIVE, repoBase, SessionsView } from "@/features/agents";
import { loadApp } from "@/features/projects/load";

function one(raw: string | string[] | undefined): string {
  return (Array.isArray(raw) ? raw[0] : raw)?.trim() ?? "";
}

export default async function AppSessionsPage({ params, searchParams }: { params: Promise<{ project: string; app: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { project, app } = await params;
  const query = await searchParams;
  const loaded = await loadApp(project, app);

  if (!loaded.ok) return null;

  const { view } = loaded;
  const base = `/projects/${view.projectId}/apps/${view.appId}/sessions`;

  try {
    const sessions = await v1.agentSessions(view.projectId, view.appId);
    const picked = sessions.items.find((s) => s.id === one(query.session)) ?? null;
    const session = picked ?? sessions.items.find((s) => ACTIVE.has(s.status)) ?? null;
    const [proposals, events] = session
      ? await Promise.all([v1.contextProposals(view.projectId, view.appId), v1.agentSessionEvents(view.projectId, view.appId, session.id).catch(() => null)])
      : [null, null];

    return (
      <div className="flex h-[calc(100dvh-15rem)] min-h-[560px] flex-col">
        <div className="mb-4 border-t border-border-subtle pt-4">
          <h1 className="text-xl font-semibold leading-7">Sessions</h1>
        </div>
        <SessionsView
          projectId={view.projectId}
          appId={view.appId}
          base={base}
          sessions={sessions.items}
          selected={session?.id ?? null}
          explicit={picked !== null}
          events={events?.items ?? []}
          eventsFailed={session !== null && events === null}
          proposals={proposals}
          repo={repoBase(view.repositoryUrl, view.sourceKind)}
        />
      </div>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
