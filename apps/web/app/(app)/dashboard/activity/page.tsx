import { PageHeader } from "@/components/layout/page";
import { dashboardOf } from "@/lib/insights";
import { pageQuery, paginate } from "@/lib/page";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { EventsTable, grouped } from "@/features/insights";
import { AuditTable } from "@/features/organization";

export const dynamic = "force-dynamic";

export default async function ActivityPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const [{ session, org }, data, params] = await Promise.all([requireOrg(), dashboardOf(), searchParams]);
  const canAudit = !!session.grants["org.manage"];
  const query = pageQuery(params);
  const page = paginate(grouped(data.events), query);
  const audit = canAudit ? await v1.auditEvents(pageQuery(params, "audit")) : null;
  const description = canAudit
    ? `Releases, deployments, CI runs and pull requests across ${org.name}, and the changes to its people, teams and default branch protection.`
    : `Releases, deployments, CI runs and pull requests across ${org.name}.`;
  return (
    <>
      <PageHeader title="Activity" description={description} />
      <EventsTable page={page} />
      {audit && (
        <div className="mt-5">
          <AuditTable page={audit} />
        </div>
      )}
    </>
  );
}
