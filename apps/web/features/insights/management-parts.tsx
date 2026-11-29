import Link from "next/link";
import type { ReactNode } from "react";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { cn } from "@/lib/utils";
import { shortDate, type Tone } from "./management-format";
import { insightsHref, PERIODS, type Period } from "./management-url";

export function InsightsTabs({ label, base, tabs, active, period }: { label: string; base: string; tabs: readonly { id: string; label: string }[]; active: string; period: Period }) {
  return (
    <nav aria-label={label} className="-mx-4 overflow-x-auto border-b border-border px-4 md:mx-0 md:px-0">
      <ul role="tablist" className="flex gap-1">
        {tabs.map((t) => (
          <li key={t.id} role="presentation" className="shrink-0">
            <Link
              href={insightsHref(base, t.id, period)}
              scroll={false}
              role="tab"
              aria-selected={t.id === active}
              className={cn("-mb-px flex h-11 items-center whitespace-nowrap border-b-2 px-3 text-sm", t.id === active ? "border-foreground text-foreground" : "border-transparent text-secondary hover:text-foreground")}
            >
              {t.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function PeriodPicker({ base, tab, period }: { base: string; tab: string; period: Period }) {
  return (
    <div role="group" aria-label="Period" className="inline-flex shrink-0 self-start rounded-[7px] border border-border p-0.5">
      {PERIODS.map((p) => (
        <Link
          key={p}
          href={insightsHref(base, tab, p)}
          scroll={false}
          aria-current={p === period ? "true" : undefined}
          className={cn("flex h-8 items-center rounded-[5px] px-3 text-[13px]", p === period ? "bg-surface-selected font-medium text-foreground" : "text-secondary hover:text-foreground")}
        >
          {p} days
        </Link>
      ))}
    </div>
  );
}

const TONES: Record<Tone, string> = { good: "text-status-ok", bad: "text-status-bad", neutral: "text-secondary" };

export function Kpi({ label, value, delta, tone = "neutral", hint, collecting }: { label: string; value: string; delta?: string | null; tone?: Tone; hint?: string; collecting?: string | null }) {
  return (
    <div className="flex min-h-[120px] flex-col rounded-[10px] border border-border bg-surface p-4">
      <span className="text-[13px] text-secondary">{label}</span>
      {collecting ? (
        <span className="mt-3 text-sm text-secondary">{collecting}</span>
      ) : (
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-[28px] font-semibold leading-none tabular-nums">{value}</span>
          {delta && <span className={cn("text-xs font-medium", TONES[tone])}>{delta}</span>}
        </div>
      )}
      {hint && <span className="mt-auto pt-2 text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}

export function collectingText(since: string | null | undefined): string {
  return since ? `Collecting since ${shortDate(since)}` : "Collecting";
}

export function Section({ title, description, aside, children, className }: { title: string; description?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <Panel className={cn("rounded-[10px]", className)}>
      <PanelHeader className="px-5" title={<span className="text-[15px]">{title}</span>} description={description} aside={aside} />
      {children}
    </Panel>
  );
}

export function Meter({ ratio, label, tone = "neutral" }: { ratio: number | null | undefined; label: string; tone?: "neutral" | "warn" }) {
  const pct = Math.max(0, Math.min(100, Math.round((ratio ?? 0) * 100)));
  return (
    <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="h-1.5 w-full overflow-hidden rounded-full bg-surface-hover">
      <div className={cn("h-full rounded-full", tone === "warn" ? "bg-status-warn" : "bg-status-run")} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Sparkline({ values, label, tone = "run" }: { values: (number | null | undefined)[]; label: string; tone?: "run" | "warn" }) {
  const top = Math.max(0, ...values.map((v) => v ?? 0));
  return (
    <div role="img" aria-label={label} className="flex h-10 items-end gap-[3px]">
      {values.map((v, i) => (
        <div key={i} className={cn("flex-1 rounded-[2px]", v === null || v === undefined ? "bg-surface-hover" : tone === "warn" ? "bg-status-warn" : "bg-status-run")} style={{ height: `${v && top ? Math.max(8, Math.round((v / top) * 100)) : 8}%` }} />
      ))}
    </div>
  );
}

export function Pager({ base, tab, period, page, perPage, total }: { base: string; tab: string; period: Period; page: number; perPage: number; total: number }) {
  const pages = Math.max(1, Math.ceil(total / perPage));
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pages" className="flex items-center justify-end gap-3 border-t border-border-subtle px-5 py-2 text-[13px] text-secondary">
      <span>
        Page {page} of {pages}
      </span>
      {page > 1 && (
        <Link href={insightsHref(base, tab, period, page - 1)} scroll={false} className="hover:text-foreground">
          Previous
        </Link>
      )}
      {page < pages && (
        <Link href={insightsHref(base, tab, period, page + 1)} scroll={false} className="hover:text-foreground">
          Next
        </Link>
      )}
    </nav>
  );
}

export function Pill({ children, tone }: { children: ReactNode; tone: "bad" | "warn" | "ok" | "neutral" | "run" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
        tone === "bad" && "border-status-bad/30 text-status-bad",
        tone === "warn" && "border-status-warn/30 text-status-warn",
        tone === "ok" && "border-status-ok/30 text-status-ok",
        tone === "run" && "border-status-run/30 text-status-run",
        tone === "neutral" && "border-border text-secondary",
      )}
    >
      {children}
    </span>
  );
}
