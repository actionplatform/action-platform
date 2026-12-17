"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { ListFooter } from "@/components/ui/list-footer";
import { Panel, PanelHeader } from "@/components/ui/panel";
import type { AgentSession } from "@/lib/api/agents";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";
import { STATUS_TONE } from "./status";

function Row({ session, href, selected }: { session: AgentSession; href: string; selected: boolean }) {
  const when = session.closed_at ?? session.updated_at;

  return (
    <li>
      <Link
        href={href}
        aria-current={selected ? "true" : undefined}
        className={cn("flex min-h-11 flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm hover:bg-surface-hover sm:flex-nowrap", selected && "bg-surface-selected")}
      >
        <Badge tone={STATUS_TONE[session.status] ?? "neutral"} className="h-5 px-2 text-[11px]">{session.status}</Badge>
        <span className="min-w-0 flex-1 truncate font-medium">{session.title}</span>
        {session.branch && <span className="shrink-0 truncate font-mono text-xs text-secondary">{session.branch}</span>}
        <span className="shrink-0 text-xs text-secondary">{session.provider}{session.actor_name ? ` · ${session.actor_name}` : ""}</span>
        <span className="shrink-0 text-xs text-secondary" suppressHydrationWarning>{relativeTime(when)}</span>
      </Link>
    </li>
  );
}

export function SessionsGroup({ id, title, description, sessions, base, selected }: { id: string; title: string; description: string; sessions: AgentSession[]; base: string; selected: string | null }) {
  const page = usePaged(sessions, id);

  return (
    <Panel>
      <PanelHeader title={<>{title} <Badge className="h-5 px-2 text-[11px]">{sessions.length}</Badge></>} description={description} />
      {sessions.length === 0 ? (
        <p className="px-4 py-3 text-[13px] text-secondary">None.</p>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {page.items.map((s) => <Row key={s.id} session={s} href={`${base}?session=${s.id}`} selected={s.id === selected} />)}
        </ul>
      )}
      <ListFooter paging={page} shown={page.items.length} noun={["session", "sessions"]} pageKey={id} />
    </Panel>
  );
}
