"use client";

import { ArrowDown, ExternalLink } from "lucide-react";
import { type RefObject, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { AgentEvent } from "@/lib/api/agents";
import { relativeTime, utc } from "@/lib/time";
import { cn } from "@/lib/utils";
import { kindIcon, kindLabel, linkLabel } from "./event-kinds";
import { SessionStatusBadge } from "./session-status-badge";
import { DOT_TONE, toneOf } from "./status";

export { kindLabel } from "./event-kinds";

export const PAGE = 50;
const NEAR_BOTTOM = 48;
const LONG = 180;

export function orderEvents(events: AgentEvent[]): AgentEvent[] {
  const unique = new Map<string, AgentEvent>();

  for (const event of events) unique.set(event.id, event);

  return [...unique.values()]
    .map((event, index) => ({ event, index, at: utc(event.created_at).getTime() }))
    .sort((a, b) => a.at - b.at || a.index - b.index)
    .map((entry) => entry.event);
}

function Detail({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const long = text.length > LONG || text.split("\n").length > 3;

  return (
    <div className="mt-1">
      <p className={cn("whitespace-pre-wrap break-words text-[13px] leading-5 text-secondary", long && !open && "line-clamp-3")}>{text}</p>
      {long && (
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="mt-1 rounded text-xs text-status-run hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
        >
          {open ? "Show less" : "Show more"}
        </button>
      )}
    </div>
  );
}

function EventRow({ event, last, fresh }: { event: AgentEvent; last: boolean; fresh: boolean }) {
  const Icon = kindIcon(event.kind, event.status);
  const tone = toneOf(event.status);
  const spinning = event.kind === "ci_run" && tone === "info";

  return (
    <li data-event={event.id} className={cn("relative flex gap-3", !last && "pb-6", fresh && "event-in")}>
      {!last && <span aria-hidden className="absolute bottom-0 left-3.5 top-8 -translate-x-1/2 border-l border-dotted border-border" />}
      <span aria-hidden className="relative z-10 flex size-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-secondary">
        <Icon className={cn("size-3.5", spinning && "motion-safe:animate-spin")} strokeWidth={1.75} />
        {event.status && <span className={cn("absolute -bottom-px -right-px size-2 rounded-full border border-surface", DOT_TONE[tone])} />}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start gap-2">
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1">
            <span className="min-w-0 break-words text-sm font-medium" title={event.title}>{event.title}</span>
            {event.status && <SessionStatusBadge status={event.status} />}
          </div>
          <time dateTime={event.created_at} title={utc(event.created_at).toLocaleString()} className="shrink-0 pt-0.5 text-xs text-secondary" suppressHydrationWarning>
            {relativeTime(event.created_at)}
          </time>
        </div>
        <div className="mt-0.5 text-xs text-muted-foreground">{kindLabel(event.kind)}</div>
        {event.detail && <Detail text={event.detail} />}
        {event.url && (
          <a
            href={event.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-1 inline-flex items-center gap-1 rounded text-xs text-status-run hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
          >
            {linkLabel(event.kind)}
            <ExternalLink aria-hidden className="size-3" strokeWidth={1.75} />
          </a>
        )}
      </div>
    </li>
  );
}

export function SessionTimeline({ events, scroller, follow = false, live = false }: { events: AgentEvent[]; scroller?: RefObject<HTMLElement | null>; follow?: boolean; live?: boolean }) {
  const ordered = useMemo(() => orderEvents(events), [events]);
  const [limit, setLimit] = useState(PAGE);
  const [fresh, setFresh] = useState<ReadonlySet<string>>(new Set());
  const [unseen, setUnseen] = useState(0);
  const known = useRef<Set<string> | null>(null);
  const atBottom = useRef(true);

  const bottom = useCallback(() => {
    const el = scroller?.current;

    if (el) el.scrollTop = el.scrollHeight;
  }, [scroller]);

  useLayoutEffect(() => {
    if (follow) bottom();
  }, [follow, bottom]);

  useEffect(() => {
    const el = scroller?.current;

    if (!el) return;

    const onScroll = () => {
      atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM;

      if (atBottom.current) setUnseen(0);
    };

    onScroll();
    el.addEventListener("scroll", onScroll, { passive: true });

    return () => el.removeEventListener("scroll", onScroll);
  }, [scroller]);

  useEffect(() => {
    if (known.current === null) {
      known.current = new Set(ordered.map((e) => e.id));
      return;
    }

    const added = ordered.filter((e) => !known.current?.has(e.id)).map((e) => e.id);

    if (added.length === 0) return;

    for (const id of added) known.current.add(id);

    setFresh((prev) => new Set([...prev, ...added]));

    if (atBottom.current) bottom();
    else setUnseen((n) => n + added.length);
  }, [ordered, bottom]);

  const hidden = Math.max(0, ordered.length - limit);
  const shown = ordered.slice(hidden);

  return (
    <section aria-label="Activity" className="relative">
      <header className="mb-4 flex items-center gap-2">
        <h3 className="text-sm font-semibold">Activity</h3>
        {live && (
          <span className="inline-flex items-center gap-1.5 text-xs text-status-run" role="status">
            <span aria-hidden className="size-1.5 rounded-full bg-status-run motion-safe:animate-pulse" />
            Live
          </span>
        )}
      </header>
      {hidden > 0 && (
        <Button variant="ghost" size="sm" className="mb-4 w-full border border-border-subtle" onClick={() => setLimit((n) => n + PAGE)}>
          Show earlier activity ({hidden})
        </Button>
      )}
      <ol aria-label="Timeline" className="flex flex-col">
        {shown.map((event, index) => <EventRow key={event.id} event={event} last={index === shown.length - 1} fresh={fresh.has(event.id)} />)}
      </ol>
      {unseen > 0 && (
        <div className="pointer-events-none sticky bottom-3 mt-3 flex justify-center">
          <Button
            size="sm"
            className="pointer-events-auto rounded-full border border-border bg-surface-selected text-foreground hover:bg-surface-hover"
            onClick={() => {
              bottom();
              setUnseen(0);
            }}
          >
            <ArrowDown aria-hidden className="size-3.5" strokeWidth={2} />
            New activity
          </Button>
        </div>
      )}
    </section>
  );
}
