"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";
import { cn } from "@/lib/utils";
import { LiveSessions } from "./live-sessions";
import { NoSession, SessionDetail } from "./session-detail";
import { SessionsPanel, type Tab } from "./sessions-panel";
import { ACTIVE } from "./status";

type Props = {
  projectId: string;
  appId: string;
  base: string;
  sessions: AgentSession[];
  selected: string | null;
  explicit: boolean;
  events: AgentEvent[];
  eventsFailed: boolean;
  proposals: ContextProposals | null;
  repo: string | null;
};

export function SessionsView({ projectId, appId, base, sessions, selected, explicit, events, eventsFailed, proposals, repo }: Props) {
  const router = useRouter();
  const [tab, setTab] = useState<Tab | null>(null);
  const [search, setSearch] = useState("");
  const [live, setLive] = useState(false);
  const [target, setTarget] = useState<string | null>(null);
  const fromList = useRef(false);
  const session = sessions.find((s) => s.id === selected) ?? null;
  const showing = tab ?? (session && !ACTIVE.has(session.status) ? "past" : "active");
  const current = target ?? selected;
  const busy = target !== null && target !== selected;

  useEffect(() => {
    setTarget(null);
  }, [selected]);

  const back = () => {
    if (fromList.current) router.back();
    else router.push(base, { scroll: false });
  };

  return (
    <div
      className={cn(
        "grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-hidden rounded-lg border border-border bg-surface",
        "md:grid-cols-[clamp(300px,32%,420px)_minmax(0,1fr)]",
      )}
    >
      <LiveSessions appId={appId} onConnection={setLive} />
      <div className={cn("min-h-0 min-w-0 flex-col border-border md:flex md:border-r", explicit ? "hidden" : "flex")}>
        <SessionsPanel
          sessions={sessions}
          base={base}
          selected={current}
          tab={showing}
          onTab={setTab}
          search={search}
          onSearch={setSearch}
          onPick={(id) => {
            fromList.current = true;
            setTarget(id);
          }}
        />
      </div>
      <div className={cn("min-h-0 min-w-0 flex-col bg-background/40 md:flex", explicit ? "flex" : "hidden")}>
        {session && proposals ? (
          <SessionDetail
            key={session.id}
            projectId={projectId}
            session={session}
            events={events}
            eventsFailed={eventsFailed}
            proposals={proposals}
            live={live}
            repo={repo}
            busy={busy}
            onBack={back}
          />
        ) : (
          <NoSession />
        )}
      </div>
    </div>
  );
}
