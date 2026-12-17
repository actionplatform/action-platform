"use client";

import { Activity } from "lucide-react";
import { useMemo } from "react";
import { PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { CARD_PER, CARD_PER_PAGE } from "@/lib/page";
import { usePaged } from "@/lib/use-paged";
import { useNow } from "@/lib/use-poll";
import { cn } from "@/lib/utils";
import { liveApi } from "./live-api";
import { LivePager } from "./live-pager";
import { LiveBadge, NothingShared, ProjectPicker } from "./live-parts";
import type { LiveScope } from "./load";
import { machineActivity, machineStatus, type Snapshot } from "./model";
import { useLiveStream } from "./use-live-stream";

const PAGE_KEY = "machines";

type Props = { snapshot: Snapshot; scope: LiveScope; canManage: boolean };

export function MachinesView({ snapshot, scope, canManage }: Props) {
  const client = useMemo(() => liveApi(scope.project), [scope.project]);
  const { state, status } = useLiveStream({ initial: snapshot, projectId: scope.project, api: client });
  const now = useNow(true, 30_000);
  const page = usePaged(state.machines, PAGE_KEY, CARD_PER);

  return (
    <>
      <PageHeader title="Machines" badge={<LiveBadge status={status} />} description="Computers running Action Studio with Live on. Routines only run while their machine is online." shortDescription="Computers running Action Studio." actions={<ProjectPicker projects={scope.projects} project={scope.project} />} />
      {state.machines.length === 0 ? (
        scope.shared ? <EmptyState icon={Activity} title="No machine is online" text="Open Action Studio on a machine with Live on." /> : <NothingShared canManage={canManage} />
      ) : (
        <>
          <ul className="grid grid-cols-1 gap-4 md:grid-cols-[repeat(auto-fill,minmax(280px,380px))]">
            {page.items.map((m) => (
              <li key={m.id} className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-4">
                <div className="flex items-start gap-2.5">
                  <span aria-hidden className={cn("mt-[7px] size-2 shrink-0 rounded-full", m.online ? "bg-status-ok" : "bg-muted-foreground")} />
                  <span className="min-w-0 flex-1 text-sm font-medium">{m.name}</span>
                  <span className="text-right text-[13px] text-secondary">{machineStatus(m, now)}</span>
                </div>
                <p className="text-[13px] text-secondary">{m.os}</p>
                <p className="font-mono text-xs text-muted-foreground">Studio {m.studio_version}</p>
                <p className="text-[13px] text-secondary">{machineActivity(m)}</p>
              </li>
            ))}
          </ul>
          <div className="mt-4 overflow-hidden rounded-lg border border-border bg-surface empty:hidden">
            <LivePager page={page} noun={["machine", "machines"]} pageKey={PAGE_KEY} sizes={CARD_PER_PAGE} />
          </div>
        </>
      )}
    </>
  );
}
