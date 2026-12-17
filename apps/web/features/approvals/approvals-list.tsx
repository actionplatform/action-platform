import { Bot, ChevronRight, Inbox } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { PageFooter, type PageState } from "@/components/ui/data-table";
import { cn } from "@/lib/utils";
import type { ApprovalList } from "@/lib/v1";
import { APPROVAL_TABS, type ApprovalTab, approvalHref, fromNow, kindLabel, progressText, requesterOf, statusOf, summaryOf, tabCount } from "./model";

export function ApprovalsTabs({ tab, counts }: { tab: ApprovalTab; counts: ApprovalList["counts"] }) {
  return (
    <nav aria-label="Requests" className="mb-5 border-b border-border">
      <ul role="tablist" className="flex gap-1">
        {APPROVAL_TABS.map(({ id, label }) => (
          <li key={id} role="presentation" className="shrink-0">
            <Link
              href={`?tab=${id}`}
              scroll={false}
              role="tab"
              aria-selected={id === tab}
              className={cn("-mb-px flex h-11 items-center gap-2 border-b-2 px-3 text-sm", id === tab ? "border-foreground text-foreground" : "border-transparent text-secondary hover:text-foreground")}
            >
              {label}
              <span className="font-mono text-xs text-secondary">{tabCount(counts, id)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function ApprovalsList({ list, tab, paging, now = Date.now() }: { list: ApprovalList; tab: ApprovalTab; paging?: PageState; now?: number }) {
  if (list.items.length === 0) {
    return (
      <div className="flex flex-col items-center gap-2 rounded-lg border border-border px-5 py-12 text-center">
        <Inbox aria-hidden className="size-6 text-muted-foreground" strokeWidth={1.5} />
        <p className="text-sm text-secondary">{tab === "pending" ? "Nothing waiting for a decision." : "No decided request yet."}</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <ul aria-label={tab === "pending" ? "Pending requests" : "Decided requests"} className="divide-y divide-border-subtle">
        {list.items.map((row) => {
          const status = statusOf(row.status);
          const summary = summaryOf(row);
          return (
            <li key={row.id}>
              <Link href={approvalHref(row.id)} className="flex items-center gap-3 bg-background px-4 py-3.5 transition-colors hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none">
                <span className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="truncate text-sm font-medium">{row.title}</span>
                  <span className="flex flex-wrap items-center gap-x-1.5 text-xs text-secondary">
                    <span>{kindLabel(row.kind)}</span>
                    {summary && (
                      <>
                        <Dot />
                        <span>{summary}</span>
                      </>
                    )}
                    <Dot />
                    <span className="inline-flex items-center gap-1">{row.agent && <Bot aria-hidden className="size-3.5" strokeWidth={1.75} />}{requesterOf(row)}</span>
                    <Dot />
                    <span suppressHydrationWarning>{fromNow(row.created_at, now)}</span>
                    {row.status === "pending" && (
                      <>
                        <Dot />
                        <span>{progressText(row)}</span>
                      </>
                    )}
                  </span>
                </span>
                {row.status === "pending" && row.can_decide && <Badge tone="inverse" className="hidden sm:inline-flex">Your turn</Badge>}
                <Badge tone={status.tone}>{status.label}</Badge>
                <ChevronRight aria-hidden className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} />
              </Link>
            </li>
          );
        })}
      </ul>
      {paging && <PageFooter paging={paging} noun={["request", "requests"]} shown={list.items.length} />}
    </div>
  );
}

function Dot() {
  return <span aria-hidden className="size-[3px] rounded-full bg-muted-foreground" />;
}
