import { Activity } from "lucide-react";
import Link from "next/link";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel, PanelHeader } from "@/components/ui/panel";
import type { DashboardEvent } from "@/lib/insights";
import { EventRow } from "@/features/insights";
import { ACTIVITY_SHOWN } from "./model";

export function ActivityPanel({ events, base }: { events: DashboardEvent[]; base: string }) {
  return (
    <Panel>
      <PanelHeader title="Recent activity" aside={<Link href={`${base}/deployments`} className="text-[13px] text-secondary hover:text-foreground focus-visible:outline-none focus-visible:text-foreground">Deployments</Link>} />
      {events.length === 0 ? (
        <EmptyState icon={Activity} title="No deployments or releases yet" text="Deployments, rollbacks, approvals of a rollout and releases of this app land here." />
      ) : (
        <ul className="divide-y divide-border-subtle">
          {events.slice(0, ACTIVITY_SHOWN).map((e, i) => <EventRow key={`${e.kind}-${e.at ?? ""}-${i}`} event={e} scoped />)}
        </ul>
      )}
    </Panel>
  );
}
