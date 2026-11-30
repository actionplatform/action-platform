import type { Schemas } from "@/lib/api";
import type { DeploymentStep } from "./strategies";

export type Traffic = Pick<Schemas["Traffic"], "current_percent" | "new_percent"> & Partial<Pick<Schemas["Traffic"], "current_version" | "new_version" | "current_release" | "new_release" | "observed" | "first_deploy">>;

const clamp = (n: number) => Math.min(100, Math.max(0, Math.round(n)));

const FAILED = new Set(["failure", "rolled_back", "rolling_back"]);

export function rolloutProgress(steps: DeploymentStep[], status: string): number {
  if (status === "success" || status === "verified") return 100;
  if (steps.length === 0) return 0;
  const done = steps.filter((s) => s.status === "succeeded" || s.status === "skipped").length;
  return Math.min(99, Math.round((done / steps.length) * 100));
}

const tone = (status: string) => (FAILED.has(status) ? "bg-status-bad" : status === "success" || status === "verified" ? "bg-status-ok" : status === "running" ? "bg-status-warn" : "bg-border-hover");

export function RolloutProgress({ steps, status, traffic }: { steps: DeploymentStep[]; status: string; traffic?: Traffic | null }) {
  const value = rolloutProgress(steps, status);
  const first = !!traffic?.first_deploy;
  const currentName = traffic?.current_release ?? traffic?.current_version;
  const newName = traffic?.new_release ?? traffic?.new_version;
  const split = !!traffic && !first && !(currentName && currentName === newName);
  const estimated = split && !traffic.observed;
  return (
    <section aria-label="Rollout progress" className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-secondary">
        <span className="inline-flex min-w-0 items-center gap-1.5">
          {first && <span className="text-foreground">First deploy ·</span>}Rollout
          {newName && <span className="truncate font-mono">{newName}</span>}
          <span className="font-mono text-foreground">{value}%</span>
        </span>
        {split && (
          <span className="text-muted-foreground">
            Traffic: new <span className="font-mono text-foreground">{clamp(traffic.new_percent)}%</span> · current <span className="font-mono text-foreground">{clamp(traffic.current_percent)}%</span>
            {estimated && " · estimated"}
          </span>
        )}
      </div>
      <div role="progressbar" aria-label={`${first ? "First deploy: " : ""}Rollout ${value}% complete`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value} className="flex h-2 overflow-hidden rounded-full border border-border bg-background">
        <div className={`${tone(status)} transition-[width]`} style={{ width: `${value}%` }} />
      </div>
    </section>
  );
}
