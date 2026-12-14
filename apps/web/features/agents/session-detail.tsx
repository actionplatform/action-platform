import { ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";
import { relativeTime } from "@/lib/time";
import { Markdown, ProposalsPanel } from "@/features/context";
import { STATUS_TONE } from "./sessions-panel";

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

export function SessionDetail({ projectId, session, events, proposals }: { projectId: string; session: AgentSession; events: AgentEvent[]; proposals: ContextProposals }) {
  const mine = { ...proposals, items: proposals.items.filter((p) => p.session_id === session.id) };
  const meta = [session.provider, session.model, session.actor_name, session.issue && `issue ${session.issue}`].filter(Boolean).join(" · ");

  return (
    <div className="flex flex-col gap-4">
      <Panel aria-label="Session">
        <PanelHeader
          title={session.title}
          description={<>{meta} · opened <span suppressHydrationWarning>{relativeTime(session.created_at)}</span>{session.closed_at && <> · closed <span suppressHydrationWarning>{relativeTime(session.closed_at)}</span></>}</>}
          aside={<div className="flex items-center gap-2">{session.branch && <Badge className="font-mono">{session.branch}</Badge>}<Badge tone={STATUS_TONE[session.status] ?? "neutral"}>{session.status}</Badge></div>}
        />
        <PanelBody className="flex flex-col gap-4">
          {session.summary && (
            <div>
              <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-secondary">Summary</h3>
              <Markdown source={session.summary} />
            </div>
          )}
          <div>
            <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-secondary">Timeline</h3>
            {events.length === 0 ? (
              <p className="text-[13px] text-secondary">Nothing recorded yet.</p>
            ) : (
              <ol aria-label="Timeline" className="flex flex-col gap-3 border-l border-border-subtle pl-3">
                {events.map((e) => <EventRow key={e.id} event={e} />)}
              </ol>
            )}
          </div>
        </PanelBody>
      </Panel>
      <ProposalsPanel projectId={projectId} appId={session.app_id} proposals={mine} />
    </div>
  );
}
