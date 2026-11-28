import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { DOT } from "./severity-badge";
import type { Severity, Summary } from "./types";

function Tile({ label, dot, children, strong }: { label: string; dot?: Severity; children: ReactNode; strong?: boolean }) {
  return (
    <div className={cn("flex flex-col gap-1.5 rounded-lg border bg-surface px-4 py-3.5", strong ? "border-border-hover bg-surface-selected" : "border-border")}>
      <span className="flex items-center gap-2 text-xs uppercase tracking-wide text-secondary">
        {dot && <span aria-hidden className={cn("size-2 rounded-full", DOT[dot])} />}
        {label}
      </span>
      <span className="text-[28px] font-semibold leading-8 tabular-nums">{children}</span>
    </div>
  );
}

function Of({ value, total }: { value: number; total: number }) {
  return <>{value} <span className="text-sm font-normal text-secondary">of {total}</span></>;
}

export function SummaryTiles({ summary }: { summary: Summary }) {
  const median = summary.median_days_to_fix;
  return (
    <section aria-label="Summary" className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
      <Tile label="Critical" dot="critical">{summary.critical}</Tile>
      <Tile label="High" dot="high">{summary.high}</Tile>
      <Tile label="Medium" dot="medium">{summary.medium}</Tile>
      <Tile label="Low" dot="low">{summary.low}</Tile>
      <Tile label="In production" strong><Of value={summary.in_production} total={summary.total} /></Tile>
      <Tile label="Fix available"><Of value={summary.fixable} total={summary.total} /></Tile>
      <Tile label="Median time to fix">{median === null ? "—" : <span>{median}<span className="text-sm font-normal text-secondary"> {median === 1 ? "day" : "days"}</span></span>}</Tile>
    </section>
  );
}

