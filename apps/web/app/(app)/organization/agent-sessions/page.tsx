import { ApiOffline } from "@/components/api-offline";
import { OrganizationSessionsView } from "@/features/agents";
import { pageQuery } from "@/lib/page";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export const dynamic = "force-dynamic";

function one(raw: string | string[] | undefined): string {
  return (Array.isArray(raw) ? raw[0] : raw)?.trim() ?? "";
}

export default async function AgentSessionsPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  await requireOrg();
  const query = await searchParams;
  const { page, per } = pageQuery(query, "", 20);
  const q = one(query.q).slice(0, 100);
  const wanted = one(query.session);

  try {
    const found = await v1.organizationAgentSessions({ page, per, q });
    const listed = found.items.find((s) => s.id === wanted) ?? null;
    const picked = listed ?? (wanted ? await v1.organizationAgentSession(wanted).catch(() => null) : null);
    const session = picked ?? found.items[0] ?? null;
    const events = session ? await v1.organizationAgentSessionEvents(session.id).catch(() => null) : null;

    return (
      <div className="flex h-[calc(100dvh-15rem)] min-h-[560px] flex-col">
        <OrganizationSessionsView
          sessions={found.items}
          total={found.total}
          page={found.page}
          per={found.per}
          q={q}
          selected={session}
          explicit={picked !== null}
          events={events?.items ?? []}
          eventsFailed={session !== null && events === null}
        />
      </div>
    );
  } catch (e) {
    return <ApiOffline error={e} />;
  }
}
