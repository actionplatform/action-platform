"use client";

import { Activity } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Cell, DataTable, Inline } from "@/components/ui/data-table";
import type { Paged } from "@/lib/page";
import { relativeTime } from "@/lib/time";
import { ICON, TONE, eventHref } from "./event-row";
import type { EventGroup } from "./events";

type Row = EventGroup & { key: string };

export function EventsTable({ page }: { page: Paged<EventGroup> }) {
  const rows: Row[] = page.items.map((g, i) => ({ ...g, key: `${g.event.kind}-${g.event.app_id}-${page.page}-${i}` }));
  return (
    <DataTable
      title="Activity"
      rows={rows}
      paging={page}
      rowKey={(r) => r.key}
      noun={["event", "events"]}
      empty={{ icon: Activity, title: "Nothing yet", text: "Releases, deployments, CI runs and pull requests land here as the apps sync." }}
      columns={[
        {
          key: "event",
          label: "Event",
          width: 36,
          render: ({ event: e, count }) => {
            const Icon = ICON[e.kind] ?? Activity;
            return (
              <Inline>
                <Icon className="size-4 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
                <Link href={eventHref(e)} className="min-w-0 truncate font-medium hover:underline underline-offset-4" title={e.title}>{e.title}</Link>
                {count > 1 && <span className="shrink-0 font-mono text-[11px] text-muted-foreground">×{count}</span>}
              </Inline>
            );
          },
        },
        { key: "detail", label: "Detail", width: 36, hideBelow: "md", render: ({ event: e }) => <Cell mono muted>{`${e.project} / ${e.app}${e.detail ? ` · ${e.detail}` : ""}`}</Cell> },
        { key: "status", label: "Status", width: 14, render: ({ event: e }) => (e.status ? <Badge tone={TONE[e.status] ?? "neutral"}>{e.status}</Badge> : null) },
        { key: "when", label: "When", width: 14, numeric: true, render: ({ event: e }) => <Cell muted>{e.at ? relativeTime(e.at) : ""}</Cell> },
      ]}
    />
  );
}
