"use client";

import { Bot, GitBranch, Search, X } from "lucide-react";
import Link from "next/link";
import { useId, useMemo, type MouseEvent } from "react";
import { EmptyState } from "@/components/ui/empty-state";
import { ListFooter } from "@/components/ui/list-footer";
import type { AgentSession } from "@/lib/api/agents";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";
import { ACTIVE, DOT_TONE, statusLabel, toneOf } from "./status";

export { ACTIVE, STATUS_TONE } from "./status";

export type Tab = "active" | "past";

export function matches(session: AgentSession, term: string): boolean {
  const needle = term.trim().toLowerCase();

  if (!needle) return true;

  return [session.title, session.branch, session.repository, session.actor_name, session.issue, session.provider, session.model].some((v) => v?.toLowerCase().includes(needle));
}

export function SessionRow({ session, href, selected, onPick }: { session: AgentSession; href: string; selected: boolean; onPick: (e: MouseEvent<HTMLAnchorElement>, id: string) => void }) {
  const when = session.closed_at ?? session.updated_at;

  return (
    <li>
      <Link
        href={href}
        scroll={false}
        aria-current={selected ? "true" : undefined}
        onClick={(e) => onPick(e, session.id)}
        className={cn(
          "relative block rounded-lg border border-transparent px-3 py-2.5 text-sm transition-colors duration-150 hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground motion-reduce:transition-none",
          selected && "border-border-subtle bg-surface-selected",
        )}
      >
        {selected && <span aria-hidden className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-status-run" />}
        <span className="line-clamp-2 break-words font-semibold leading-5" title={session.title}>{session.title}</span>
        {session.branch && (
          <span className="mt-1 flex items-center gap-1.5 text-xs text-secondary" title={session.branch}>
            <GitBranch aria-hidden className="size-3 shrink-0" strokeWidth={1.75} />
            <span className="truncate font-mono">{session.branch}</span>
          </span>
        )}
        <span className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-secondary">
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className={cn("size-1.5 rounded-full", DOT_TONE[toneOf(session.status)])} />
            {statusLabel(session.status)}
          </span>
          {session.actor_name && <span className="max-w-[10rem] truncate" title={session.actor_name}>· {session.actor_name}</span>}
          <span className="ml-auto shrink-0" suppressHydrationWarning>{relativeTime(when)}</span>
        </span>
      </Link>
    </li>
  );
}

function Tabs({ tab, counts, onTab, panel }: { tab: Tab; counts: Record<Tab, number>; onTab: (t: Tab) => void; panel: string }) {
  const labels: [Tab, string][] = [["active", "Active"], ["past", "Past"]];

  return (
    <div role="tablist" aria-label="Session state" className="flex gap-4 border-b border-border px-3">
      {labels.map(([id, label]) => (
        <button
          key={id}
          type="button"
          role="tab"
          id={`${panel}-tab-${id}`}
          aria-selected={tab === id}
          aria-controls={panel}
          onClick={() => onTab(id)}
          className={cn(
            "-mb-px flex h-10 items-center gap-2 border-b-2 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground motion-reduce:transition-none",
            tab === id ? "border-status-run text-foreground" : "border-transparent text-secondary hover:text-foreground",
          )}
        >
          {label}
          <span className="rounded-full border border-border px-1.5 text-[11px] leading-4 text-secondary">{counts[id]}</span>
        </button>
      ))}
    </div>
  );
}

type Props = {
  sessions: AgentSession[];
  base: string;
  selected: string | null;
  tab: Tab;
  onTab: (tab: Tab) => void;
  search: string;
  onSearch: (value: string) => void;
  onPick?: (id: string) => void;
};

function Empty({ tab, searching }: { tab: Tab; searching: boolean }) {
  if (searching) return <EmptyState icon={Search} title="No sessions found" text="Try a different search." />;

  if (tab === "active") return <EmptyState icon={Bot} title="No active sessions" text="Running sessions will appear here." />;

  return <EmptyState icon={Bot} title="No past sessions" text="Completed sessions will appear here." />;
}

export function SessionsPanel({ sessions, base, selected, tab, onTab, search, onSearch, onPick }: Props) {
  const panel = useId();
  const term = search.trim();
  const found = useMemo(() => sessions.filter((s) => matches(s, term)), [sessions, term]);
  const active = useMemo(() => found.filter((s) => ACTIVE.has(s.status)), [found]);
  const past = useMemo(() => found.filter((s) => !ACTIVE.has(s.status)), [found]);
  const items = tab === "active" ? active : past;
  const page = usePaged(items, tab);

  const pick = (_: MouseEvent<HTMLAnchorElement>, id: string) => onPick?.(id);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <Tabs tab={tab} counts={{ active: active.length, past: past.length }} onTab={onTab} panel={panel} />
      <div className="border-b border-border-subtle p-3">
        <label className="relative block">
          <span className="sr-only">Search sessions</span>
          <Search aria-hidden className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-secondary" strokeWidth={1.75} />
          <input
            type="text"
            value={search}
            onChange={(e) => onSearch(e.target.value)}
            placeholder="Search sessions..."
            autoComplete="off"
            className="h-9 w-full rounded-md border border-border bg-background pl-8 pr-8 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
          />
          {search && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => onSearch("")}
              className="absolute right-1.5 top-1/2 flex size-6 -translate-y-1/2 items-center justify-center rounded text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
            >
              <X aria-hidden className="size-3.5" strokeWidth={1.75} />
            </button>
          )}
        </label>
      </div>
      <div role="tabpanel" id={panel} aria-labelledby={`${panel}-tab-${tab}`} className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2">
        {page.items.length === 0 ? (
          <Empty tab={tab} searching={term.length > 0} />
        ) : (
          <ul aria-label={tab === "active" ? "Active sessions" : "Past sessions"} className="flex flex-col gap-1">
            {page.items.map((s) => <SessionRow key={s.id} session={s} href={`${base}?session=${s.id}`} selected={s.id === selected} onPick={pick} />)}
          </ul>
        )}
      </div>
      <ListFooter paging={page} shown={page.items.length} noun={["session", "sessions"]} pageKey={tab} />
    </div>
  );
}
