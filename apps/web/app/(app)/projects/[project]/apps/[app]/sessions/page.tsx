import { ApiOffline } from "@/components/api-offline";
import { v1 } from "@/lib/v1";
import { LiveSessions, SessionDetail, SessionsPanel } from "@/features/agents";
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
    const picked = one(query.session);
    const session = sessions.items.find((s) => s.id === picked) ?? sessions.items[0] ?? null;
    const [events, proposals] = session
      ? await Promise.all([v1.agentSessionEvents(view.projectId, view.appId, session.id), v1.contextProposals(view.projectId, view.appId)])
      : [null, null];

    return (
      <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <LiveSessions appId={view.appId} />
        <SessionsPanel sessions={sessions.items} base={base} selected={session?.id ?? null} />
        {session && events && proposals && <SessionDetail projectId={view.projectId} session={session} events={events.items} proposals={proposals} />}
      </div>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
