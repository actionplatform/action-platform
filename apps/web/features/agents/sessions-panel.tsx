import { Bot } from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel } from "@/components/ui/panel";
import type { AgentSession } from "@/lib/api/agents";
import { SessionsGroup } from "./sessions-group";
import { ACTIVE } from "./status";

export { ACTIVE, STATUS_TONE } from "./status";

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
      <SessionsGroup id="active" title="Active" description="Sessions still running or waiting for a person" sessions={active} base={base} selected={selected} />
      <SessionsGroup id="past" title="Past" description="Closed sessions, newest first" sessions={past} base={base} selected={selected} />
    </div>
  );
}
