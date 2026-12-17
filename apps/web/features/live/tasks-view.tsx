"use client";

import { ListChecks } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { usePaged } from "@/lib/use-paged";
import { useNow } from "@/lib/use-poll";
import { cn } from "@/lib/utils";
import type { LiveSettingsRow } from "@/lib/v1";
import { liveApi } from "./live-api";
import { LiveBadge, NothingShared, ProjectPicker } from "./live-parts";
import type { LiveScope } from "./load";
import { filterTasks, pickStatus, pickTask, STATUS_FILTERS, taskCounts, type Snapshot } from "./model";
import { TaskDetail } from "./task-detail";
import { TASKS_PAGE_KEY, TaskList } from "./task-list";
import { useLiveStream } from "./use-live-stream";
import { useUrlParams } from "./use-url-params";

type Props = { snapshot: Snapshot; scope: LiveScope; audiences: Record<string, LiveSettingsRow>; canManage: boolean };

export function TasksView({ snapshot, scope, audiences, canManage }: Props) {
  const [params, setParams] = useUrlParams(["status", "task"]);
  const client = useMemo(() => liveApi(scope.project), [scope.project]);
  const [openKey, setOpenKey] = useState<string | null>(params.task);
  const { state, status } = useLiveStream({ initial: snapshot, projectId: scope.project, api: client, selected: openKey });
  const first = useRef(new Set(snapshot.tasks.map((t) => t.key)));
  const filter = pickStatus(params.status);
  const counts = taskCounts(state.tasks);
  const shown = filterTasks(state.tasks, filter);
  const page = usePaged(shown, TASKS_PAGE_KEY);
  const open = pickTask(shown, params.task);
  const now = useNow(counts.running > 0, 1000);
  const openId = open?.key ?? null;

  useEffect(() => {
    setOpenKey(openId);
  }, [openId]);

  return (
    <>
      <PageHeader title="Tasks" badge={<LiveBadge status={status} />} description="Tasks created by routines and by hand, as they run on your team's machines." shortDescription="Tasks running on your team's machines." actions={<ProjectPicker projects={scope.projects} project={scope.project} />} />
      {!scope.shared ? (
        <NothingShared canManage={canManage} />
      ) : (
        <>
          <div role="tablist" aria-label="Task status" className="mb-5 flex gap-1 overflow-x-auto border-b border-border">
            {STATUS_FILTERS.map((f) => (
              <button key={f.id} type="button" role="tab" aria-selected={filter === f.id} onClick={() => setParams({ status: f.id === "all" ? null : f.id, task: null, [`${TASKS_PAGE_KEY}_page`]: null })} className={cn("-mb-px flex h-11 shrink-0 items-center gap-1.5 border-b-2 px-3 text-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground", filter === f.id ? "border-foreground text-foreground" : "border-transparent text-secondary hover:text-foreground")}>
                {f.label}
                <span className="font-mono text-[11px] text-muted-foreground">{counts[f.id]}</span>
              </button>
            ))}
          </div>
          {shown.length === 0 ? (
            <EmptyState icon={ListChecks} title="No tasks here" text={filter === "all" ? "Tasks appear here as Action Studio starts them." : "No task has this status."} />
          ) : (
            <div className="flex flex-wrap items-start gap-5">
              <div className="min-w-0 flex-[1_1_380px]">
                <TaskList page={page} routines={state.routines} selected={open?.key ?? null} now={now} seen={first.current} onSelect={(key) => setParams({ task: key })} />
              </div>
              {open && (
                <div className="min-w-0 flex-[1.2_1_380px]">
                  <TaskDetail task={open} routines={state.routines} audience={audiences[open.project.id]?.audience ?? null} head={state.logHead[open.key] ?? 0} polling={status !== "live"} />
                </div>
              )}
            </div>
          )}
        </>
      )}
    </>
  );
}
