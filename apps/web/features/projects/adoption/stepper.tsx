import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { STEPS, type Step } from "./model";

export function Stepper({ step, counts, reachable, onGo }: { step: Step; counts: number; reachable: (to: Step) => boolean; onGo: (to: Step) => void }) {
  return (
    <nav aria-label="Install steps">
      <ol className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {STEPS.map((s, i) => {
          const n = (i + 1) as Step;
          const done = n < step;
          const current = n === step;
          return (
            <li key={s.title}>
              <button
                type="button"
                disabled={!current && !reachable(n)}
                aria-current={current ? "step" : undefined}
                onClick={() => onGo(n)}
                className={cn(
                  "flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground disabled:cursor-not-allowed disabled:opacity-50",
                  current ? "border-foreground bg-surface" : "border-border hover:border-border-hover hover:bg-surface-hover",
                )}
              >
                <span aria-hidden="true" className={cn("flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-medium", current ? "border-foreground bg-foreground text-primary-foreground" : done ? "border-status-ok/30 bg-status-ok/10 text-status-ok" : "border-border text-secondary")}>
                  {done ? <Check className="size-3.5" strokeWidth={2} /> : n}
                </span>
                <span className="min-w-0 text-sm font-medium">
                  {s.title}
                  <small className="block truncate text-xs font-normal text-secondary">{s.hint(counts)}</small>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
