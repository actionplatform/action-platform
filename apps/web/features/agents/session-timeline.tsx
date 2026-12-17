"use client";

import { ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ListFooter } from "@/components/ui/list-footer";
import type { AgentEvent } from "@/lib/api/agents";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { STATUS_TONE } from "./status";

const KIND: Record<string, string> = {
  branch: "Branch",
  commit: "Commit",
  push: "Push",
  pull_request: "Pull request",
  ci_run: "CI run",
  test_result: "Tests",
  note: "Note",
};

export function kindLabel(kind: string): string {
  return KIND[kind] ?? kind.replace(/_/g, " ");
}

function EventRow({ event }: { event: AgentEvent }) {
  return (
    <li className="relative pl-6">
      <span aria-hidden className="absolute left-0 top-1.5 size-2.5 rounded-full border border-border bg-surface" />
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
        <span className="text-xs font-medium text-secondary">{kindLabel(event.kind)}</span>
        {event.status && <Badge tone={STATUS_TONE[event.status] ?? "neutral"} className="h-5 px-2 text-[11px]">{event.status}</Badge>}
        {event.url ? (
          <a href={event.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-w-0 items-center gap-1 truncate font-medium hover:underline underline-offset-4">
            {event.title} <ExternalLink className="size-3 shrink-0 text-secondary" strokeWidth={1.75} />
          </a>
        ) : (
          <span className="min-w-0 truncate font-medium">{event.title}</span>
        )}
        <span className="ml-auto shrink-0 text-xs text-secondary" suppressHydrationWarning>{relativeTime(event.created_at)}</span>
      </div>
      {event.detail && <p className="mt-1 whitespace-pre-wrap text-[13px] text-secondary">{event.detail}</p>}
    </li>
  );
}

export function SessionTimeline({ events }: { events: AgentEvent[] }) {
  const page = usePaged(events, "events");

  return (
    <>
      <ol aria-label="Timeline" className="flex flex-col gap-3 border-l border-border-subtle pl-3">
        {page.items.map((e) => <EventRow key={e.id} event={e} />)}
      </ol>
      <ListFooter paging={page} shown={page.items.length} noun={["event", "events"]} pageKey="events" />
    </>
  );
}
