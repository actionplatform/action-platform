import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { AgentEvent, AgentSession } from "@/lib/api/agents";
import type { ContextProposals } from "@/lib/api/context";
import { relativeTime } from "@/lib/time";
import { Markdown, ProposalsPanel } from "@/features/context";
import { SessionTimeline } from "./session-timeline";
import { STATUS_TONE } from "./status";

export { kindLabel } from "./session-timeline";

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
              <SessionTimeline events={events} />
            )}
          </div>
        </PanelBody>
      </Panel>
      <ProposalsPanel projectId={projectId} appId={session.app_id} proposals={mine} />
    </div>
  );
}
