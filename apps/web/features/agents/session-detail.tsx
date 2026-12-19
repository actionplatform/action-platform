"use client";

import { Activity, ArrowLeft, Check, Copy, ExternalLink, FolderGit2, GitBranch, MousePointerClick } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/utils";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";
import { Markdown, ProposalsPanel } from "@/features/context";
import { relativeTime } from "@/lib/time";
import { branchUrl, issueUrl } from "./links";
import { SessionStatusBadge } from "./session-status-badge";
import { SessionTimeline } from "./session-timeline";
import { ACTIVE } from "./status";

export { kindLabel } from "./event-kinds";

const COPIED_MS = 1500;

function BranchLine({ branch, href }: { branch: string; href: string | null }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(branch);
      setCopied(true);
      setTimeout(() => setCopied(false), COPIED_MS);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="flex min-w-0 items-center gap-1.5 text-[13px]">
      <GitBranch aria-hidden className="size-3.5 shrink-0 text-secondary" strokeWidth={1.75} />
      <span className="min-w-0 truncate font-mono" title={branch}>{branch}</span>
      <Button size="icon" variant="ghost" aria-label={copied ? "Branch copied" : "Copy branch name"} className="size-6" onClick={copy}>
        {copied ? <Check aria-hidden className="size-3.5 text-status-ok" strokeWidth={2.5} /> : <Copy aria-hidden className="size-3.5" strokeWidth={1.75} />}
      </Button>
      <span role="status" className="sr-only">{copied ? "Branch copied" : ""}</span>
      {href && (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Open branch in repository"
          className="flex size-6 items-center justify-center rounded text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"
        >
          <ExternalLink aria-hidden className="size-3.5" strokeWidth={1.75} />
        </a>
      )}
    </div>
  );
}

function Meta({ session, repo }: { session: AgentSession; repo: string | null }) {
  const issue = issueUrl(repo, session.issue);
  const parts = [
    <span key="provider">{session.provider}</span>,
    session.model && <span key="model">{session.model}</span>,
    session.actor_name && <span key="owner">{session.actor_name}</span>,
    session.issue && (
      <span key="issue">
        {issue ? <a href={issue} target="_blank" rel="noopener noreferrer" className="text-status-run hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">Issue {session.issue}</a> : `Issue ${session.issue}`}
      </span>
    ),
    <span key="opened" suppressHydrationWarning>Opened {relativeTime(session.created_at)}</span>,
    session.closed_at && <span key="closed" suppressHydrationWarning>Closed {relativeTime(session.closed_at)}</span>,
  ].filter(Boolean);

  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-secondary">
      {parts.map((part, i) => (
        <span key={i} className="inline-flex items-center gap-2">
          {i > 0 && <span aria-hidden className="text-border-hover">·</span>}
          {part}
        </span>
      ))}
    </div>
  );
}

export function NoSession() {
  return <EmptyState icon={MousePointerClick} title="Select a session" text="Choose a session to view its activity." className="m-auto" />;
}

type Props = {
  projectId?: string | null;
  session: AgentSession;
  events: AgentEvent[];
  proposals?: ContextProposals | null;
  eventsFailed?: boolean;
  live?: boolean;
  repo?: string | null;
  busy?: boolean;
  onBack?: () => void;
};

export function SessionDetail({ projectId, session, events, proposals, eventsFailed = false, live = false, repo = null, busy = false, onBack }: Props) {
  const router = useRouter();
  const scroller = useRef<HTMLDivElement>(null);
  const mine = proposals ? { ...proposals, items: proposals.items.filter((p) => p.session_id === session.id) } : null;
  const running = ACTIVE.has(session.status);

  return (
    <section aria-label="Session" aria-busy={busy || undefined} className="flex min-h-0 min-w-0 flex-col">
      <header className="flex flex-col gap-2 border-b border-border px-4 py-3 md:px-5">
        {onBack && (
          <Button variant="ghost" size="sm" className="-ml-2 self-start md:hidden" onClick={onBack}>
            <ArrowLeft aria-hidden className="size-4" strokeWidth={1.75} />
            Back to sessions
          </Button>
        )}
        <div className="flex items-start justify-between gap-3">
          <h2 className="min-w-0 break-words text-base font-semibold leading-6">{session.title}</h2>
          <SessionStatusBadge status={session.status} className="mt-0.5" />
        </div>
        <Meta session={session} repo={repo} />
        {session.repository && (
          <div className="flex min-w-0 items-center gap-1.5 text-[13px] text-secondary">
            <FolderGit2 aria-hidden className="size-3.5 shrink-0" strokeWidth={1.75} />
            <span className="min-w-0 truncate font-mono" title={session.repository}>{session.repository}</span>
          </div>
        )}
        {session.branch && <BranchLine branch={session.branch} href={branchUrl(repo, session.branch)} />}
      </header>
      <div ref={scroller} className={cn("min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-4 transition-opacity motion-reduce:transition-none md:px-5", busy && "opacity-60")}>
        <div className="flex flex-col gap-6">
          {session.summary && (
            <section aria-label="Summary">
              <h3 className="mb-2 text-sm font-semibold">Summary</h3>
              <Markdown source={session.summary} />
            </section>
          )}
          {mine && projectId && session.app_id && <ProposalsPanel projectId={projectId} appId={session.app_id} proposals={mine} />}
          {eventsFailed ? (
            <div role="alert" className="flex items-center justify-between gap-3 rounded-md border border-border px-3 py-2 text-[13px]">
              <span className="text-status-bad">Could not load activity.</span>
              <Button size="sm" variant="outline" onClick={() => router.refresh()}>Retry</Button>
            </div>
          ) : events.length === 0 ? (
            <section aria-label="Activity">
              <h3 className="text-sm font-semibold">Activity</h3>
              <EmptyState icon={Activity} title="No activity yet" text="Events will appear as the session progresses." />
            </section>
          ) : (
            <SessionTimeline events={events} scroller={scroller} follow={running} live={live && running} />
          )}
        </div>
      </div>
    </section>
  );
}
