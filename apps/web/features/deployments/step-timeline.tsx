"use client";

import { Check, ChevronRight, Circle, CircleDashed, Loader2, Pause, X } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { LiveLog } from "@/features/jobs";
import { cn } from "@/lib/utils";
import { when } from "./job-state";
import { type Cycle, type DeploymentStep, type GroupTone, SHIFTS, type StepTone, cycleLabel, groupTone, skippedTogether, stepDetail, stepLabel, stepTone, stepWeight, timelineOf } from "./strategies";

type Look = { icon: typeof Check; className: string; spin?: boolean };

const ICONS: Record<StepTone, Look> = {
  done: { icon: Check, className: "border-status-ok/40 bg-status-ok/10 text-status-ok" },
  active: { icon: Loader2, className: "border-status-warn/40 bg-status-warn/10 text-status-warn", spin: true },
  failed: { icon: X, className: "border-status-bad/40 bg-status-bad/10 text-status-bad" },
  waiting: { icon: Pause, className: "border-status-run/40 bg-status-run/10 text-status-run" },
  skipped: { icon: Circle, className: "border-border bg-surface text-muted-foreground" },
};

const PENDING: Look = { icon: CircleDashed, className: "border-border bg-surface text-muted-foreground" };

const HEADER = "flex w-full min-w-0 items-center gap-2 rounded-md px-2 py-2 text-left text-sm";

function timing(step: DeploymentStep): string | null {
  if (!step.started_at) return null;
  const from = new Date(step.started_at).getTime();
  const to = step.finished_at ? new Date(step.finished_at).getTime() : null;
  if (to === null || Number.isNaN(from) || Number.isNaN(to)) return when(step.started_at);
  const s = Math.max(0, Math.round((to - from) / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
}

const isActive = (step: DeploymentStep) => step.status === "running" || step.status === "waiting";

function expandable(step: DeploymentStep): boolean {
  const data = step.result?.data;
  return !!step.job_id || !!step.result?.detail || (!!data && Object.keys(data).length > 0);
}

function Marker({ icon: Icon, className, spin }: Look) {
  return (
    <span aria-hidden className={cn("absolute left-0 top-1.5 z-10 inline-flex size-[23px] items-center justify-center rounded-full border", className)}>
      <Icon className={cn("size-3", spin && "animate-spin")} strokeWidth={2} />
    </span>
  );
}

const lookOf = (tone: GroupTone): Look => (tone === "pending" ? PENDING : ICONS[tone]);

function Item({ last, status, look, nested, children }: { last: boolean; status?: string; look: Look; nested?: boolean; children: ReactNode }) {
  return (
    <li className={cn("relative", nested ? "pl-8" : "pl-9")} data-status={status}>
      {!last && <span aria-hidden className="absolute bottom-0 left-[11px] top-[29px] border-l border-dotted border-border-hover" />}
      <Marker {...look} />
      {children}
    </li>
  );
}

function Toggle({ open, onToggle, children }: { open: boolean; onToggle: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-expanded={open} onClick={onToggle} className={cn(HEADER, "hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground")}>
      {children}
      <ChevronRight aria-hidden className={cn("size-3.5 shrink-0 text-secondary transition-transform", open && "rotate-90")} strokeWidth={1.75} />
    </button>
  );
}

function Details({ step }: { step: DeploymentStep }) {
  const detail = step.result?.detail || null;
  const data = step.result?.data ?? null;
  const json = data && Object.keys(data).length > 0 ? JSON.stringify(data, null, 2) : null;
  if (step.job_id) {
    return (
      <div className="mb-2 ml-2 space-y-1.5">
        <LiveLog jobId={step.job_id} live={step.status === "running"} title={`${stepLabel(step.kind)} log`} maxHeight="max-h-60" />
        {detail && <p className="whitespace-pre-wrap break-words text-[13px] text-secondary">{detail}</p>}
      </div>
    );
  }
  return <pre className="mb-2 ml-2 max-h-60 overflow-auto rounded-lg border border-border bg-background p-3 font-mono text-xs leading-5 text-secondary [overflow-wrap:anywhere] whitespace-pre-wrap">{[detail, json].filter(Boolean).join("\n\n")}</pre>;
}

function Row({ step, last, open, quiet, onToggle }: { step: DeploymentStep; last: boolean; open: boolean; quiet?: boolean; onToggle: () => void }) {
  const weight = stepWeight(step);
  const note = quiet && step.status === "skipped" ? null : stepDetail(step);
  const time = timing(step);
  const more = expandable(step);
  const content = (
    <>
      <span className="shrink-0 font-medium">{stepLabel(step.kind)}</span>
      {weight !== null && <span className="shrink-0 rounded-full border border-border px-1.5 font-mono text-xs text-secondary">{weight}% target</span>}
      {note && <span className="min-w-0 truncate text-[13px] text-secondary">{note}</span>}
      <span className="ml-auto min-w-0 truncate text-xs text-secondary" suppressHydrationWarning>{time}</span>
    </>
  );
  return (
    <Item last={last} status={step.status} nested={quiet !== undefined} look={step.status === "pending" ? PENDING : ICONS[stepTone(step.status)]}>
      {more ? <Toggle open={open} onToggle={onToggle}>{content}</Toggle> : <div className={HEADER}>{content}</div>}
      {open && more && <Details step={step} />}
    </Item>
  );
}

const needsAttention = (steps: DeploymentStep[]) => steps.some((s) => s.status === "failed" || isActive(s));

type Controls = { openOf: (step: DeploymentStep) => boolean; flip: (key: string, open: boolean) => void };

function Shifts({ cycles, last, chosen, controls, toggle }: { cycles: Cycle[]; last: boolean; chosen: Record<string, boolean>; controls: Controls; toggle: (key: string, open: boolean) => void }) {
  const all = cycles.flatMap((c) => c.steps);
  const skipped = skippedTogether(all);
  const open = chosen[SHIFTS] ?? true;
  return (
    <Item last={last} status="group" look={lookOf(groupTone(all))}>
      <Toggle open={open} onToggle={() => toggle(SHIFTS, open)}>
        <span className="font-medium">Traffic shifts</span>
        {skipped && <Badge>Skipped</Badge>}
        <span className="ml-auto" />
      </Toggle>
      {skipped?.reason && <p className="ml-2 text-[13px] text-secondary">{skipped.reason}</p>}
      {open && (
        <ol aria-label="Traffic shifts" className="pb-1">
          {cycles.map((cycle, i) => {
            const key = `${SHIFTS}:${cycle.weight}:${i}`;
            const cycleOpen = chosen[key] ?? needsAttention(cycle.steps);
            return (
              <Item key={key} nested last={i === cycles.length - 1} status="cycle" look={lookOf(groupTone(cycle.steps))}>
                <div className="border-t border-border-subtle first:border-t-0">
                  <Toggle open={cycleOpen} onToggle={() => toggle(key, cycleOpen)}>
                    <span className="shrink-0 font-medium">{cycle.weight}% target</span>
                    <span className="ml-auto min-w-0 truncate text-[13px] text-secondary">{cycleLabel(cycle)}</span>
                  </Toggle>
                  {cycleOpen && (
                    <ol aria-label={`${cycle.weight}% target steps`}>
                      {cycle.steps.map((s, j) => (
                        <Row key={s.id} step={s} last={j === cycle.steps.length - 1} quiet={!!skipped} open={controls.openOf(s)} onToggle={() => controls.flip(s.id, controls.openOf(s))} />
                      ))}
                    </ol>
                  )}
                </div>
              </Item>
            );
          })}
        </ol>
      )}
    </Item>
  );
}

export function StepTimeline({ steps }: { steps: DeploymentStep[] }) {
  const [chosen, setChosen] = useState<Record<string, boolean>>({});
  if (steps.length === 0) return <p className="text-[13px] text-secondary">No steps recorded yet.</p>;
  const items = timelineOf(steps);
  const openOf = (step: DeploymentStep) => expandable(step) && (chosen[step.id] ?? isActive(step));
  const toggle = (key: string, open: boolean) => setChosen((c) => ({ ...c, [key]: !open }));
  const controls: Controls = { openOf, flip: toggle };

  return (
    <ol aria-label="Deployment steps">
      {items.map((item, i) => {
        const last = i === items.length - 1;
        if (item.type === "shifts") return <Shifts key={SHIFTS} cycles={item.cycles} last={last} chosen={chosen} controls={controls} toggle={toggle} />;
        const step = item.step;
        return <Row key={step.id} step={step} last={last} open={openOf(step)} onToggle={() => toggle(step.id, openOf(step))} />;
      })}
    </ol>
  );
}
