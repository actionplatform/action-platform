"use client";

import { ChevronRight, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { LogView } from "@/components/ui/log-view";
import type { LogLine } from "@/lib/log-buffer";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";
import type { LiveStepRow } from "@/lib/v1";
import { LivePager } from "./live-pager";
import { STEP_EFFECT, STEP_STATUS, stepApps } from "./model";

export const STEPS_PAGE_KEY = "steps";

type Props = { steps: LiveStepRow[]; lines: Record<string, LogLine[]>; statusOnly: boolean };

function Step({ step, lines, showApp, statusOnly }: { step: LiveStepRow; lines: LogLine[]; showApp: boolean; statusOnly: boolean }) {
  const [open, setOpen] = useState(false);
  const status = STEP_STATUS[step.status] ?? { label: step.status, tone: "neutral" as const };
  const effect = STEP_EFFECT[step.effect] ?? { label: step.effect, tone: "neutral" as const, irreversible: false };
  const panel = `step-${step.app_name}-${step.step_id}`.replace(/\s+/g, "-");

  return (
    <li className={cn("rounded-md border border-border-subtle", effect.irreversible && "border-status-bad/40")}>
      <button type="button" aria-expanded={open} aria-controls={panel} onClick={() => setOpen((v) => !v)} className="flex w-full min-w-0 items-start gap-2 px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground">
        <ChevronRight aria-hidden className={cn("mt-0.5 size-3.5 shrink-0 text-secondary transition-transform motion-reduce:transition-none", open && "rotate-90")} strokeWidth={1.75} />
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span className="break-words text-sm text-foreground">{step.title}</span>
          <span className="flex flex-wrap items-center gap-1.5">
            <Badge tone={status.tone}>{status.label}</Badge>
            <Badge tone={effect.tone} className={cn("gap-1", effect.irreversible && "font-semibold")}>
              {effect.irreversible && <TriangleAlert aria-hidden className="size-3" strokeWidth={2} />}
              {effect.label}
            </Badge>
            {showApp && <span className="break-all font-mono text-[11px] text-muted-foreground">{step.app_name}</span>}
          </span>
        </span>
      </button>
      {open && (
        <div id={panel} className="space-y-3 border-t border-border-subtle px-3 py-3">
          {step.tool && <p className="text-[13px] text-secondary">Tool <span className="break-all font-mono">{step.tool}</span></p>}
          {step.output && <p className="whitespace-pre-wrap break-words text-[13px] text-secondary"><span className="block text-xs text-muted-foreground">Output</span>{step.output}</p>}
          {step.error && <p role="alert" className="whitespace-pre-wrap break-words text-[13px] text-status-bad"><span className="block text-xs text-muted-foreground">Error</span>{step.error}</p>}
          {statusOnly ? (
            <p className="text-[13px] text-muted-foreground">This project shares status only. Log lines stay on the machine.</p>
          ) : (
            <LogView lines={lines} total={lines.length} revision={lines.length} running={false} empty="No log lines for this step." title="Step log" maxHeight="max-h-48" />
          )}
        </div>
      )}
    </li>
  );
}

export function TaskSteps({ steps, lines, statusOnly }: Props) {
  const page = usePaged(steps, STEPS_PAGE_KEY);

  if (steps.length === 0) return null;

  const showApp = stepApps(steps) > 1;

  return (
    <section aria-label="Steps" className="space-y-2">
      <h3 className="text-[13px] text-secondary">Steps</h3>
      <ol className="space-y-2">
        {page.items.map((s) => (
          <Step key={`${s.app_name}/${s.step_id}`} step={s} lines={lines[s.step_id] ?? []} showApp={showApp} statusOnly={statusOnly} />
        ))}
      </ol>
      <LivePager page={page} noun={["step", "steps"]} pageKey={STEPS_PAGE_KEY} />
    </section>
  );
}
