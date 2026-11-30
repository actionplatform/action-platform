import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { CalendarView } from "@/features/freezes";

export const dynamic = "force-dynamic";

export default async function CalendarPage() {
  const { org } = await requireOrg();
  let error: string | null = null;
  const [calendar, freezes, projects] = await Promise.all([
    v1.calendar().catch((e) => { error = failed(e).error; return null; }),
    v1.freezes().catch(() => null),
    v1.projects(org.id).catch(() => []),
  ]);
  const manageable = new Set(freezes?.manageable_projects ?? []);
  const named = projects.map((p) => ({ id: p.id, name: p.name }));

  return (
    <>
      <PageHeader title="Calendar" description={`Production deploys that happened and the freeze windows that hold them, in ${calendar?.timezone ?? "the organization's time zone"}.`} shortDescription="Production deploys and freeze windows." />
      {calendar ? (
        <CalendarView initial={calendar} canCreateOrganization={!!freezes?.can_create_organization} manageableProjects={named.filter((p) => manageable.has(p.id))} projects={named} />
      ) : (
        <p role="alert" className="text-sm text-status-bad">{error ?? "The calendar could not be loaded."}</p>
      )}
    </>
  );
}
