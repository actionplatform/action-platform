"use client";

import { Bot, Search, X } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { EmptyState } from "@/components/ui/empty-state";
import { ListFooter } from "@/components/ui/list-footer";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import { cn } from "@/lib/utils";
import { NoSession, SessionDetail } from "./session-detail";
import { SessionRow } from "./sessions-panel";

type Props = {
  sessions: AgentSession[];
  total: number;
  page: number;
  per: number;
  q: string;
  selected: AgentSession | null;
  explicit: boolean;
  events: AgentEvent[];
  eventsFailed: boolean;
};

export function OrganizationSessionsView({ sessions, total, page, per, q, selected, explicit, events, eventsFailed }: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [search, setSearch] = useState(q);

  const go = (term: string) => {
    const next = new URLSearchParams(params.toString());
    next.delete("session");
    next.delete("page");

    if (term.trim()) next.set("q", term.trim());
    else next.delete("q");

    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    go(search);
  };

  const hrefOf = (id: string) => {
    const next = new URLSearchParams(params.toString());
    next.set("session", id);

    return `${pathname}?${next.toString()}`;
  };

  return (
    <div
      className={cn(
        "grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-hidden rounded-lg border border-border bg-surface",
        "md:grid-cols-[clamp(300px,32%,420px)_minmax(0,1fr)]",
      )}
    >
      <div className={cn("min-h-0 min-w-0 flex-col border-border md:flex md:border-r", explicit ? "hidden" : "flex")}>
        <form role="search" onSubmit={submit} className="border-b border-border-subtle p-3">
          <label className="relative block">
            <span className="sr-only">Search agent sessions</span>
            <Search aria-hidden className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-secondary" strokeWidth={1.75} />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search title, branch, repository, person..."
              autoComplete="off"
              className="h-9 w-full rounded-md border border-border bg-background pl-8 pr-8 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
            />
            {search && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  setSearch("");
                  go("");
                }}
                className="absolute right-1.5 top-1/2 flex size-6 -translate-y-1/2 items-center justify-center rounded text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
              >
                <X aria-hidden className="size-3.5" strokeWidth={1.75} />
              </button>
            )}
          </label>
        </form>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2">
          {sessions.length === 0 ? (
            q ? (
              <EmptyState icon={Search} title="No sessions found" text="Try a different search." />
            ) : (
              <EmptyState icon={Bot} title="No agent sessions yet" text="Sessions run outside any app of the platform appear here." />
            )
          ) : (
            <ul aria-label="Agent sessions" className="flex flex-col gap-1">
              {sessions.map((s) => (
                <SessionRow key={s.id} session={s} href={hrefOf(s.id)} selected={s.id === selected?.id} onPick={() => undefined} />
              ))}
            </ul>
          )}
        </div>
        <ListFooter paging={{ total, page, per }} shown={sessions.length} noun={["session", "sessions"]} />
      </div>
      <div className={cn("min-h-0 min-w-0 flex-col bg-background/40 md:flex", explicit ? "flex" : "hidden")}>
        {selected ? (
          <SessionDetail key={selected.id} session={selected} events={events} eventsFailed={eventsFailed} onBack={() => router.push(pathname, { scroll: false })} />
        ) : (
          <NoSession />
        )}
      </div>
    </div>
  );
}
