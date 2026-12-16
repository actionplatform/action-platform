import { cn } from "@/lib/utils";
import type { StepState } from "./model";

const BAR: Record<StepState, string> = { done: "bg-status-ok", current: "bg-status-run", failed: "bg-status-bad", pending: "bg-border" };
const TEXT: Record<StepState, string> = { done: "text-secondary", current: "text-foreground", failed: "text-status-bad", pending: "text-muted-foreground" };
const SPOKEN: Record<StepState, string> = { done: "done", current: "in progress", failed: "failed", pending: "not started" };

export function StageStepper({ steps }: { steps: { id: string; label: string; state: StepState }[] }) {
  return (
    <ol aria-label="Stages" className="flex flex-wrap gap-2">
      {steps.map((s) => (
        <li key={s.id} aria-current={s.state === "current" ? "step" : undefined} className="flex min-w-20 flex-1 flex-col gap-1.5 text-xs">
          <span aria-hidden className={cn("block h-1 rounded-sm", BAR[s.state])} />
          <span className={TEXT[s.state]}>{s.label}<span className="sr-only">, {SPOKEN[s.state]}</span></span>
        </li>
      ))}
    </ol>
  );
}
