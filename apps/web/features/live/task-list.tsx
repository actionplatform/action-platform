import { Panel } from "@/components/ui/panel";
import type { Paged } from "@/lib/page";
import { cn } from "@/lib/utils";
import type { LiveRoutineRow } from "@/lib/v1";
import { LivePager } from "./live-pager";
import { elapsedLabel, sourceLine, stageLabel, TASK_DOT, TASK_LABEL, type TaskRow } from "./model";

export const TASKS_PAGE_KEY = "tasks";

const COLUMNS = "grid grid-cols-[minmax(0,1fr)_96px_64px] items-center gap-3 px-4";

type Props = { page: Paged<TaskRow>; routines: LiveRoutineRow[]; selected: string | null; now: number; seen: Set<string>; onSelect: (key: string) => void };

export function TaskList({ page, routines, selected, now, seen, onSelect }: Props) {
  return (
    <Panel aria-label="Tasks">
      <div className={cn(COLUMNS, "h-9 border-b border-border-subtle text-xs font-medium text-secondary")}>
        <span>Task</span>
        <span>Stage</span>
        <span className="text-right">Elapsed</span>
      </div>
      <ul>
        {page.items.map((t) => (
          <li key={t.key} className={cn(!seen.has(t.key) && "page-in")}>
            <button
              type="button"
              aria-pressed={selected === t.key}
              onClick={() => onSelect(t.key)}
              className={cn(COLUMNS, "w-full border-b border-border-subtle py-2.5 text-left transition-colors last:border-b-0 hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground", selected === t.key && "bg-surface-selected")}
            >
              <span className="flex min-w-0 items-start gap-2.5">
                <span aria-hidden className={cn("mt-[7px] size-2 shrink-0 rounded-full", TASK_DOT[t.status] ?? "bg-muted-foreground")} />
                <span className="min-w-0">
                  <span className="block wrap-anywhere text-sm font-medium">{t.title}</span>
                  <span className="block truncate text-xs text-muted-foreground">{sourceLine(t, routines)}</span>
                </span>
              </span>
              <span className="text-sm text-secondary">
                {stageLabel(t)}
                <span className="sr-only">, {TASK_LABEL[t.status] ?? t.status}</span>
              </span>
              <span className="text-right font-mono text-[13px] text-secondary">{elapsedLabel(t, now)}</span>
            </button>
          </li>
        ))}
      </ul>
      <LivePager page={page} noun={["task", "tasks"]} pageKey={TASKS_PAGE_KEY} />
    </Panel>
  );
}
