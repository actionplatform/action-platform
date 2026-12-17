"use client";

import { useCallback, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { LogLine } from "@/lib/log-buffer";
import { utc } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { LiveAudience, LiveLogLine, LiveRoutineRow } from "@/lib/v1";
import { sourceLine, stepStates, TASK_LABEL, TASK_TONE, visibilityLine, type TaskRow } from "./model";
import { RunLog } from "./run-log";
import { StageStepper } from "./stage-stepper";
import { TaskSteps } from "./task-steps";

const NEEDS_STUDIO = "Needs Studio commands";
const STEP_LINES = 500;

function stamped(line: LiveLogLine): LogLine {
  return { seq: line.line_no, line: `${utc(line.at).toLocaleTimeString("en-GB", { hour12: false })}  ${line.text}` };
}

function linkLabel(kind: string, url: string): string {
  const last = url.split("?")[0].replace(/\/$/, "").split("/").pop() ?? "";

  return /^\d+$/.test(last) ? `${kind} #${last}` : kind;
}

type Props = { task: TaskRow; routines: LiveRoutineRow[]; audience: LiveAudience | null; head: number; polling: boolean };

export function TaskDetail({ task, routines, audience, head, polling }: Props) {
  const running = task.status === "running";
  const { issue_url: issue, pull_request_url: pull } = task.links;
  const [stepLines, setStepLines] = useState<Record<string, LogLine[]>>({});
  const addStepLines = useCallback((lines: LiveLogLine[]) => {
    setStepLines((prev) => {
      const next = { ...prev };

      for (const l of lines) next[l.step_id as string] = [...(next[l.step_id as string] ?? []), stamped(l)].slice(-STEP_LINES);

      return next;
    });
  }, []);
  const resetStepLines = useCallback(() => setStepLines({}), []);

  return (
    <div className="flex flex-col gap-5">
      <Panel aria-label="Task detail">
        <PanelHeader title={task.title} aside={<Badge tone={TASK_TONE[task.status] ?? "neutral"}>{TASK_LABEL[task.status] ?? task.status}</Badge>} />
        <PanelBody className="space-y-4">
          <p className="text-sm text-secondary">
            {sourceLine(task, routines)} on {task.machine.name}.
            {issue && <> <a href={issue} target="_blank" rel="noreferrer" className="text-foreground underline underline-offset-2">{linkLabel("Issue", issue)}</a>.</>}
            {pull && <> <a href={pull} target="_blank" rel="noreferrer" className="text-foreground underline underline-offset-2">{linkLabel("Pull request", pull)}</a>.</>}
          </p>
          <StageStepper steps={stepStates(task)} />
          <TaskSteps steps={task.steps ?? []} lines={stepLines} statusOnly={task.detail === "status"} />
          {task.summary && !running && <p className="text-sm text-secondary">{task.summary}</p>}
          <div className="flex flex-wrap gap-2">
            <a href={`action-studio://task/${encodeURIComponent(task.task_id)}`} className={cn(buttonVariants({ variant: "outline" }))}>Open in Studio</a>
            <span title={NEEDS_STUDIO}><Button variant="outline" disabled title={NEEDS_STUDIO}>Cancel task</Button></span>
          </div>
          <p className="text-[13px] text-muted-foreground">{visibilityLine(audience, task.detail)}</p>
        </PanelBody>
      </Panel>
      <RunLog taskKey={task.key} running={running} statusOnly={task.detail === "status"} head={head} polling={polling} onStepLines={addStepLines} onReset={resetStepLines} />
    </div>
  );
}
