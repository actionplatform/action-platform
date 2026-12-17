"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { usePaged } from "@/lib/use-paged";
import type { LiveRoutineRow, LiveRunRow } from "@/lib/v1";
import { liveRoutineRuns } from "./actions";
import { LivePager } from "./live-pager";
import { AUTONOMY, dayLabel, runResult } from "./model";

export const RUNS_PAGE_KEY = "runs";

const NEEDS_STUDIO = "Needs Studio commands";

type Props = { routine: LiveRoutineRow; revision: number; now: number; read?: typeof liveRoutineRuns };

export function RoutineDetail({ routine, revision, now, read = liveRoutineRuns }: Props) {
  const [runs, setRuns] = useState<LiveRunRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const page = usePaged(runs ?? [], RUNS_PAGE_KEY);

  useEffect(() => {
    let current = true;

    read(routine.key).then((r) => {
      if (!current) return;

      if (r.ok) {
        setRuns(r.data);
        setError(null);
      } else {
        setError(r.error);
      }
    });

    return () => {
      current = false;
    };
  }, [routine.key, revision, read]);

  return (
    <Panel aria-label="Routine detail">
      <PanelHeader title={routine.name} aside={<span title={NEEDS_STUDIO}><Button variant="outline" size="sm" disabled title={NEEDS_STUDIO}>Run now</Button></span>} />
      <PanelBody className="space-y-4">
        {routine.skill_names.length > 0 && (
          <ul aria-label="Skills" className="flex flex-wrap gap-2">
            {routine.skill_names.map((s) => <li key={s} className="rounded-full border border-border px-2 py-0.5 text-xs font-medium text-secondary">{s}</li>)}
          </ul>
        )}
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-[13px]">
          <dt className="text-muted-foreground">Schedule</dt>
          <dd className="text-secondary">{routine.schedule_label || "Not scheduled"}</dd>
          <dt className="text-muted-foreground">Autonomy</dt>
          <dd className="text-secondary">{AUTONOMY[routine.autonomy] ?? routine.autonomy}</dd>
          <dt className="text-muted-foreground">Apps</dt>
          <dd className="text-secondary">{routine.app_names.length > 0 ? routine.app_names.join(", ") : "None"}</dd>
          <dt className="text-muted-foreground">Next run</dt>
          <dd className="text-secondary">{dayLabel(routine.next_run_at, now)}</dd>
          <dt className="text-muted-foreground">Machine</dt>
          <dd className="text-secondary">{routine.machine.name}</dd>
        </dl>
        <p className="text-[13px] text-muted-foreground">Edited in Action Studio. Read only here.</p>
        <section aria-label="Recent runs">
          <h3 className="mb-1 text-[13px] text-secondary">Recent runs</h3>
          {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
          {!error && runs !== null && runs.length === 0 && <p className="border-t border-border-subtle py-2.5 text-[13px] text-muted-foreground">No runs yet.</p>}
          <ul>
            {page.items.map((r) => (
              <li key={r.run_id} className="grid grid-cols-[120px_minmax(0,1fr)] gap-3 border-t border-border-subtle py-2.5 text-[13px]">
                <span className="text-muted-foreground">{dayLabel(r.at, now)}</span>
                <span>{runResult(r)}</span>
              </li>
            ))}
          </ul>
          <LivePager page={page} noun={["run", "runs"]} pageKey={RUNS_PAGE_KEY} />
        </section>
      </PanelBody>
    </Panel>
  );
}
