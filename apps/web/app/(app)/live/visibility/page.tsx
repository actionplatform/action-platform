import { redirect } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { LiveError, VisibilityView } from "@/features/live";
import { loadSharing, pickProject } from "@/features/live/load";

export const dynamic = "force-dynamic";

export default async function LiveVisibilityPage({ searchParams }: { searchParams: Promise<{ project?: string | string[] }> }) {
  const { session } = await requireOrg();
  if (!session.grants["project.manage"]) redirect("/live/tasks");

  try {
    const sharing = await loadSharing(await v1.projects());
    const project = pickProject(sharing.map((s) => s.project), (await searchParams).project);

    return <VisibilityView sharing={sharing} project={project} />;
  } catch (e) {
    return (
      <>
        <PageHeader title="Visibility" />
        <LiveError reason={failed(e).error} />
      </>
    );
  }
}
