import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { LiveError, TasksView } from "@/features/live";
import { loadAudiences, loadLive } from "@/features/live/load";

export const dynamic = "force-dynamic";

export default async function LiveTasksPage({ searchParams }: { searchParams: Promise<{ project?: string | string[] }> }) {
  const { session } = await requireOrg();

  try {
    const { scope, snapshot } = await loadLive((await searchParams).project);
    const audiences = await loadAudiences(snapshot);

    return <TasksView key={scope.project ?? "all"} snapshot={snapshot} scope={scope} audiences={audiences} canManage={!!session.grants["project.manage"]} />;
  } catch (e) {
    return (
      <>
        <PageHeader title="Tasks" />
        <LiveError reason={failed(e).error} />
      </>
    );
  }
}
