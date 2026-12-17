"use client";

import { Repeat } from "lucide-react";
import { useMemo } from "react";
import { PageHeader } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel } from "@/components/ui/panel";
import { usePaged } from "@/lib/use-paged";
import { useNow } from "@/lib/use-poll";
import { cn } from "@/lib/utils";
import { liveApi } from "./live-api";
import { LivePager } from "./live-pager";
import { LiveBadge, NothingShared, ProjectPicker } from "./live-parts";
import type { LiveScope } from "./load";
import { routineBadge, type Snapshot } from "./model";
import { RoutineDetail, RUNS_PAGE_KEY } from "./routine-detail";
import { useLiveStream } from "./use-live-stream";
import { useUrlParams } from "./use-url-params";

const PAGE_KEY = "routines";

const COLUMNS = "grid grid-cols-[minmax(0,1fr)_128px_88px] items-center gap-3 px-4";

type Props = { snapshot: Snapshot; scope: LiveScope; canManage: boolean };

export function RoutinesView({ snapshot, scope, canManage }: Props) {
  const [params, setParams] = useUrlParams(["routine", "archived"]);
  const client = useMemo(() => liveApi(scope.project), [scope.project]);
  const { state, status } = useLiveStream({ initial: snapshot, projectId: scope.project, api: client });
  const now = useNow(true, 30_000);
  const archived = params.archived === "1";
  const hiding = state.routines.filter((r) => r.state === "archived").length;
  const routines = archived ? state.routines : state.routines.filter((r) => r.state !== "archived");
  const open = routines.find((r) => r.key === params.routine) ?? routines[0] ?? null;
  const page = usePaged(routines, PAGE_KEY);

  return (
    <>
      <PageHeader title="Routines" badge={<LiveBadge status={status} />} description="Scheduled autonomous tasks. Created and edited in Action Studio." shortDescription="Scheduled tasks from Action Studio." actions={<ProjectPicker projects={scope.projects} project={scope.project} />} />
      {!scope.shared ? (
        <NothingShared canManage={canManage} />
      ) : routines.length === 0 ? (
        <EmptyState icon={Repeat} title="No routines here" text="Routines appear when Action Studio publishes them." />
      ) : (
        <div className="flex flex-wrap items-start gap-5">
          <div className="min-w-0 flex-[1_1_380px]">
            <Panel aria-label="Routines">
              <div className={cn(COLUMNS, "h-9 border-b border-border-subtle text-xs font-medium text-secondary")}>
                <span>Routine</span>
                <span>Schedule</span>
                <span>State</span>
              </div>
              <ul>
                {page.items.map((r) => {
                  const badge = routineBadge(r, state.tasks);

                  return (
                    <li key={r.key}>
                      <button type="button" aria-pressed={open?.key === r.key} onClick={() => setParams({ routine: r.key, [`${RUNS_PAGE_KEY}_page`]: null })} className={cn(COLUMNS, "w-full border-b border-border-subtle py-2.5 text-left transition-colors last:border-b-0 hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground", open?.key === r.key && "bg-surface-selected")}>
                        <span className="min-w-0">
                          <span className="block text-sm font-medium">{r.name}</span>
                          <span className="block truncate text-xs text-muted-foreground">{r.machine.name}{r.online ? "" : " (offline)"}</span>
                        </span>
                        <span className="text-sm text-secondary">{r.schedule_label || "Not scheduled"}</span>
                        <span><Badge tone={badge.tone}>{badge.label}</Badge></span>
                      </button>
                    </li>
                  );
                })}
              </ul>
              <LivePager page={page} noun={["routine", "routines"]} pageKey={PAGE_KEY} />
            </Panel>
            {(hiding > 0 || archived) && (
              <Button variant="ghost" size="sm" className="mt-2" onClick={() => setParams({ archived: archived ? null : "1", [`${PAGE_KEY}_page`]: null })}>{archived ? "Hide archived" : `Show archived (${hiding})`}</Button>
            )}
          </div>
          {open && (
            <div className="min-w-0 flex-[1.1_1_380px]">
              <RoutineDetail routine={open} revision={state.runs[open.key] ?? 0} now={now} />
            </div>
          )}
        </div>
      )}
    </>
  );
}
