"use client";

import { Check, Circle, CircleDot, ExternalLink, GitMerge, Minus, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { Grants } from "@/lib/permissions";
import type { ChangeRunRow } from "@/lib/v1";
import { useStatusPoll } from "@/lib/use-poll";
import { cn } from "@/lib/utils";
import { changeRunStatus, mergeChangeRun } from "./actions";
import { isActive, mergeBlocker, type StageState, timelineOf } from "./change-runs";

const POLL_MS = 10000;

function runSignature(run: ChangeRunRow): string {
  return JSON.stringify(run);
}
const ICON: Record<StageState, typeof Check> = { done: Check, current: CircleDot, stopped: X, skipped: Minus, todo: Circle };
const STATUS: Record<string, { label: string; tone: "neutral" | "ok" | "bad" | "inverse" }> = {
  queued: { label: "Queued", tone: "neutral" },
  running: { label: "Running", tone: "neutral" },
  waiting_ci: { label: "Waiting on CI", tone: "neutral" },
  releasing: { label: "Releasing", tone: "neutral" },
  deploying: { label: "Deploying", tone: "neutral" },
  open: { label: "Pull request open", tone: "inverse" },
  blocked: { label: "Stopped", tone: "bad" },
  failed: { label: "Failed", tone: "bad" },
  done: { label: "Done", tone: "ok" },
};

type Props = { projectId: string; appId: string; can: Grants; run: ChangeRunRow };

export function ChangeRunCard({ projectId, appId, can, run }: Props) {
  const router = useRouter();
  const [problems, setProblems] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const active = isActive(run);
  const stages = timelineOf(run);
  const status = STATUS[run.status] ?? { label: run.status, tone: "neutral" as const };
  const canPlan = run.mergeable && !!can["app.release"];
  const blocker = mergeBlocker(can, run, problems);
  const base = `/projects/${projectId}/apps/${appId}`;
  const merged = stages.some((s) => s.id === "merged" && s.state === "done");

  const read = useCallback(() => changeRunStatus(projectId, appId, run.id), [projectId, appId, run.id]);
  useStatusPoll({ enabled: active, ms: POLL_MS, read, signature: runSignature, current: runSignature(run) });

  useEffect(() => {
    if (!canPlan) return;
    let live = true;
    mergeChangeRun(projectId, appId, run.id, true).then((r) => {
      if (!live) return;
      if (r.ok) setProblems(r.data.plan.problems);
      else setError(r.error);
    });
    return () => { live = false; };
  }, [canPlan, projectId, appId, run.id]);

  const merge = () => start(async () => {
    setError(null);
    const r = await mergeChangeRun(projectId, appId, run.id, false);
    if (r.ok) router.refresh(); else setError(r.error);
  });

  return (
    <Panel>
      <PanelHeader
        title={run.title}
        description={`${run.mode === "automatic" ? "Automatic" : "Manual"}${run.branch ? ` · ${run.branch}${run.base ? ` → ${run.base}` : ""}` : ""}`}
        aside={<Badge tone={status.tone}>{status.label}</Badge>}
      />
      <PanelBody className="space-y-3 text-sm">
        <ol aria-label="Change run timeline" className="space-y-1.5">
          {stages.map((s) => {
            const Icon = ICON[s.state];
            return (
              <li key={s.id} data-state={s.state} className="flex items-start gap-2">
                <Icon aria-hidden className={cn("mt-0.5 size-4 shrink-0", s.state === "stopped" ? "text-status-bad" : s.state === "done" ? "text-foreground" : "text-secondary")} strokeWidth={1.75} />
                <span className={cn("w-28 shrink-0", s.state === "todo" && "text-secondary")}>{s.label}</span>
                <span className="min-w-0 break-words font-mono text-[12px] text-secondary">{s.detail}</span>
              </li>
            );
          })}
        </ol>
        {run.reason && !active && <p className={cn("text-[13px]", run.status === "blocked" || run.status === "failed" ? "text-status-bad" : "text-secondary")}>{run.reason}</p>}
        <div className="flex flex-wrap gap-3 text-[13px]">
          {run.issue && <a href={run.issue.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 underline underline-offset-4">Issue #{run.issue.number} <ExternalLink className="size-3.5" strokeWidth={1.75} /></a>}
          {run.pull_request && <a href={run.pull_request.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 underline underline-offset-4">Pull request #{run.pull_request.number} <ExternalLink className="size-3.5" strokeWidth={1.75} /></a>}
        </div>
        {run.mergeable && (
          <div className="space-y-2 rounded-md border border-border p-3">
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" onClick={merge} disabled={pending || !!blocker || (canPlan && problems === null)}><GitMerge className="size-4" strokeWidth={1.75} /> {pending ? "Merging…" : "Merge"}</Button>
              {canPlan && problems === null && !error && <span className="text-[13px] text-secondary">Checking the merge plan…</span>}
            </div>
            {blocker && <p className="text-[13px] text-secondary">{blocker}</p>}
          </div>
        )}
        {merged && !run.release && run.status === "done" && (
          <div className="flex flex-wrap gap-2">
            <Link href={`${base}/releases`} className="inline-flex h-8 items-center rounded-md border border-border px-3 text-[13px] hover:border-border-hover">Release</Link>
            <Link href={`${base}/deployments`} className="inline-flex h-8 items-center rounded-md border border-border px-3 text-[13px] hover:border-border-hover">Deploy</Link>
          </div>
        )}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{error}</div>}
      </PanelBody>
    </Panel>
  );
}
