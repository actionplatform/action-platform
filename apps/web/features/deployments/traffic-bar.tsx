export function TrafficBar({ weight }: { weight: number }) {
  const value = Math.min(100, Math.max(0, Math.round(weight)));
  const current = 100 - value;
  return (
    <section aria-label="Traffic split" className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-secondary">
        <span className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2 rounded-full bg-border-hover" />Current version <span className="font-mono text-foreground">{current}%</span></span>
        <span className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2 rounded-full bg-status-ok" />New version <span className="font-mono text-foreground">{value}%</span></span>
      </div>
      <div role="progressbar" aria-label={`New version receives ${value}% of traffic, current version ${current}%`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value} className="flex h-2 overflow-hidden rounded-full border border-border bg-background">
        <div className="bg-border-hover transition-[width]" style={{ width: `${current}%` }} />
        <div className="bg-status-ok transition-[width]" style={{ width: `${value}%` }} />
      </div>
    </section>
  );
}
