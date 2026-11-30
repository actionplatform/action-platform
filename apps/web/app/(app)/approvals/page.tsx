import { PageHeader } from "@/components/layout/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { ApprovalsList, ApprovalsTabs, pickApprovalTab } from "@/features/approvals";

export const dynamic = "force-dynamic";

export default async function ApprovalsPage({ searchParams }: { searchParams: Promise<{ tab?: string | string[] }> }) {
  await requireOrg();
  const tab = pickApprovalTab((await searchParams).tab);
  let error: string | null = null;
  const list = await v1.approvals(tab).catch((e) => { error = failed(e).error; return null; });

  return (
    <>
      <PageHeader title="Approvals" description="Requests on your teams' projects: the ones you may decide and the ones you made. Each goes to the team roles its policy names." shortDescription="Requests you may decide or made." />
      {list ? (
        <>
          <ApprovalsTabs tab={tab} counts={list.counts} />
          <ApprovalsList list={list} tab={tab} />
        </>
      ) : (
        <p role="alert" className="text-sm text-status-bad">{error ?? "The approvals could not be loaded."}</p>
      )}
    </>
  );
}
