import { PageHeader } from "@/components/layout/page";
import { clampPage, pageQuery, paginate } from "@/lib/page";
import { failed } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { ApprovalsList, ApprovalsTabs, pickApprovalTab } from "@/features/approvals";

export const dynamic = "force-dynamic";

export default async function ApprovalsPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  await requireOrg();
  const params = await searchParams;
  const tab = pickApprovalTab(params.tab);
  let error: string | null = null;
  const list = await v1.approvals(tab).catch((e) => { error = failed(e).error; return null; });

  const query = list ? clampPage(pageQuery(params), list.items.length) : null;
  const page = list && query ? paginate(list.items, query) : null;

  return (
    <>
      <PageHeader title="Approvals" description="Requests on your teams' projects: the ones you may decide and the ones you made. Each goes to the team roles its policy names." shortDescription="Requests you may decide or made." />
      {list && page ? (
        <>
          <ApprovalsTabs tab={tab} counts={list.counts} />
          <ApprovalsList list={{ ...list, items: page.items }} tab={tab} paging={{ total: page.total, page: page.page, per: page.per }} />
        </>
      ) : (
        <p role="alert" className="text-sm text-status-bad">{error ?? "The approvals could not be loaded."}</p>
      )}
    </>
  );
}
