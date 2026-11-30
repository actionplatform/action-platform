import { Layers } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { relativeTime } from "@/lib/time";
import { CriticalityBadge } from "@/features/scopes";
import type { Environment } from "./model";

const TONE: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = { verified: "success", success: "success", unverified: "warning", failure: "danger", aborted: "danger", rolled_back: "warning", rolling_back: "warning", running: "info", queued: "info", paused: "info", awaiting_approval: "info" };

const link = "text-[13px] text-secondary hover:text-foreground focus-visible:outline-none focus-visible:text-foreground";

export function EnvironmentsPanel({ environments, history, capped = false, base, canAddScope }: { environments: Environment[]; history: boolean; capped?: boolean; base: string; canAddScope: boolean }) {
  return (
    <Panel>
      <PanelHeader title="Environments" aside={<Link href={`${base}/scopes`} className={link}>Scopes</Link>} />
      {environments.length === 0 ? (
        <EmptyState
          icon={Layers}
          title="No scopes registered"
          text="Scopes name where this app runs; deployments to them show here."
          action={canAddScope && <Link href={`${base}/scopes/new`} className="text-[13px] text-foreground underline-offset-4 hover:underline">Add a scope</Link>}
        />
      ) : (
        <>
          <div className="hidden grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_minmax(0,1.2fr)] gap-4 border-b border-border-subtle px-4 py-2 text-xs text-muted-foreground md:grid">
            <span>Scope</span>
            <span>Running</span>
            <span>Last deployment</span>
          </div>
          <ul className="divide-y divide-border-subtle">
            {environments.map((e) => <Row key={e.name} env={e} history={history} capped={capped} base={base} />)}
          </ul>
        </>
      )}
      {!history && environments.length > 0 && <div className="border-t border-border px-4 py-2.5 text-xs text-muted-foreground">Deployment history is unavailable right now.</div>}
    </Panel>
  );
}

function Row({ env, history, capped, base }: { env: Environment; history: boolean; capped: boolean; base: string }) {
  return (
    <li className="grid grid-cols-1 gap-2 px-4 py-3 text-sm md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_minmax(0,1.2fr)] md:items-center md:gap-4">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <span className="truncate font-mono font-medium">{env.name}</span>
        <CriticalityBadge value={env.criticality} />
        <span className="text-xs text-muted-foreground">{env.kind}</span>
      </div>
      <div className="flex min-w-0 items-baseline gap-2">
        <span className="shrink-0 text-xs text-muted-foreground md:hidden">Running</span>
        {!history ? (
          <span className="text-muted-foreground">—</span>
        ) : env.running.length === 0 ? (
          <span className="text-secondary">{capped ? "Not in recent history" : "Not deployed"}</span>
        ) : (
          <ul className="min-w-0 space-y-0.5">
            {env.running.map((r) => (
              <li key={r.target} className="flex min-w-0 items-baseline gap-1.5">
                <span className="truncate font-mono text-[13px]">{r.version}</span>
                {env.running.length > 1 && <span className="truncate text-xs text-muted-foreground">{r.target}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <span className="shrink-0 text-xs text-muted-foreground md:hidden">Last deployment</span>
        {env.last ? (
          <>
            <Badge tone={TONE[env.last.status] ?? "neutral"}>{env.last.status.replace(/_/g, " ")}</Badge>
            {env.last.jobId ? (
              <Link href={`${base}/deployments/${env.last.jobId}`} className="min-w-0 truncate font-mono text-[13px] underline-offset-4 hover:underline">{env.last.version}</Link>
            ) : (
              <span className="min-w-0 truncate font-mono text-[13px]">{env.last.version}</span>
            )}
            {env.last.at && <span className="text-[13px] text-secondary tabular-nums" suppressHydrationWarning>{relativeTime(env.last.at)}</span>}
          </>
        ) : (
          <span className="text-muted-foreground">{history && !capped ? "None" : "—"}</span>
        )}
      </div>
    </li>
  );
}
