import { PageHeader } from "@/components/layout/page";
import { dashboardOf } from "@/lib/insights";
import { pageQuery, paginate } from "@/lib/page";
import { requireOrg } from "@/lib/session";
import { EventsTable, grouped } from "@/features/insights";

export const dynamic = "force-dynamic";

export default async function ActivityPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const [{ org }, data, params] = await Promise.all([requireOrg(), dashboardOf(), searchParams]);
  const query = pageQuery(params);
  const page = paginate(grouped(data.events), query);
  return (
    <>
      <PageHeader title="Activity" description={`Releases, deployments, CI runs and pull requests across ${org.name}.`} />
      <EventsTable page={page} />
    </>
  );
}
