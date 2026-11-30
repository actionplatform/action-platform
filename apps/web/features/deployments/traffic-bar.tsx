import type { Schemas } from "@/lib/api";

export type Traffic = Pick<Schemas["Traffic"], "current_percent" | "new_percent"> & Partial<Pick<Schemas["Traffic"], "current_version" | "new_version" | "current_release" | "new_release" | "observed" | "first_deploy">>;

const clamp = (n: number) => Math.min(100, Math.max(0, Math.round(n)));

export function TrafficBar({ traffic, progress }: { traffic: Traffic; progress?: number }) {
  const estimated = !traffic.observed;
  const currentName = traffic.current_release ?? traffic.current_version;
  const newName = traffic.new_release ?? traffic.new_version;
  const first = !!traffic.first_deploy;
  const rollout = first && progress !== undefined;
  const value = clamp(rollout ? progress : traffic.new_percent);
  const current = clamp(traffic.current_percent);
  return (
    <section aria-label={rollout ? "Rollout progress" : "Traffic split"} className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-secondary">
        {!first && (
          <span className="inline-flex min-w-0 items-center gap-1.5">
            <span aria-hidden className="size-2 shrink-0 rounded-full bg-border-hover" />Current version
            {currentName && <span className="truncate font-mono">{currentName}</span>}
            <span className="font-mono text-foreground">{current}%</span>
          </span>
        )}
        {estimated && <span className="text-muted-foreground">Estimated from completed steps</span>}
        <span className="inline-flex min-w-0 items-center gap-1.5">
          <span aria-hidden className="size-2 shrink-0 rounded-full bg-status-ok" />
          {first && <span className="text-foreground">First deploy ·</span>}New version
          {newName && <span className="truncate font-mono">{newName}</span>}
          {rollout && <span>· rollout</span>}
          <span className="font-mono text-foreground">{value}%</span>
        </span>
      </div>
      <div role="progressbar" aria-label={`${first ? (rollout ? `First deploy: rollout ${value}% complete` : `First deploy: new version receives ${value}% of traffic`) : `New version receives ${value}% of traffic, current version ${current}%`}${estimated ? ", estimated" : ""}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value} className="flex h-2 overflow-hidden rounded-full border border-border bg-background">
        <div className="bg-border-hover transition-[width]" style={{ width: `${current}%` }} />
        <div className="bg-status-ok transition-[width]" style={{ width: `${value}%` }} />
      </div>
    </section>
  );
}
