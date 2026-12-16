import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { LiveError, RoutinesView } from "@/features/live";
import { loadLive } from "@/features/live/load";

export const dynamic = "force-dynamic";

export default async function LiveRoutinesPage({ searchParams }: { searchParams: Promise<{ project?: string | string[] }> }) {
  const { session } = await requireOrg();

  try {
    const { scope, snapshot } = await loadLive((await searchParams).project);

    return <RoutinesView key={scope.project ?? "all"} snapshot={snapshot} scope={scope} canManage={!!session.grants["project.manage"]} />;
  } catch (e) {
    return (
      <>
        <PageHeader title="Routines" />
        <LiveError reason={failed(e).error} />
      </>
    );
  }
}
