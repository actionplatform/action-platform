import { Bot } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel, PanelHeader } from "@/components/ui/panel";
import type { AgentSession } from "@/lib/api/agents";
import { relativeTime } from "@/lib/time";
import { cn } from "@/lib/utils";

export const ACTIVE = new Set(["running", "waiting"]);

export const STATUS_TONE: Record<string, "success" | "danger" | "neutral" | "warning" | "info"> = {
  running: "info",
  waiting: "warning",
  done: "success",
  cancelled: "neutral",
  failed: "danger",
  passed: "success",
  success: "success",
  failure: "danger",
};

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

function Group({ title, description, sessions, base, selected }: { title: string; description: string; sessions: AgentSession[]; base: string; selected: string | null }) {
  return (
    <Panel>
      <PanelHeader title={<>{title} <Badge className="h-5 px-2 text-[11px]">{sessions.length}</Badge></>} description={description} />
      {sessions.length === 0 ? (
        <p className="px-4 py-3 text-[13px] text-secondary">None.</p>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {sessions.map((s) => <Row key={s.id} session={s} href={`${base}?session=${s.id}`} selected={s.id === selected} />)}
        </ul>
      )}
    </Panel>
  );
}

export function SessionsPanel({ sessions, base, selected }: { sessions: AgentSession[]; base: string; selected: string | null }) {
  if (sessions.length === 0) {
    return (
      <Panel>
        <EmptyState icon={Bot} title="No agent sessions yet" text="A coding agent opens a session when it starts work on this app; its branches, commits, pull requests and CI runs show here." />
      </Panel>
    );
  }

  const active = sessions.filter((s) => ACTIVE.has(s.status));
  const past = sessions.filter((s) => !ACTIVE.has(s.status));

  return (
    <div className="flex flex-col gap-4">
      <Group title="Active" description="Sessions still running or waiting for a person" sessions={active} base={base} selected={selected} />
      <Group title="Past" description="Closed sessions, newest first" sessions={past} base={base} selected={selected} />
    </div>
  );
}
