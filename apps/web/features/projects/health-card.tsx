import type { ReactNode } from "react";
import { Check, CircleDashed, GitCommitHorizontal, ShieldCheck, TriangleAlert, type LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { GitflowPromptButton } from "./gitflow-prompt";
import type { AppView } from "./model";

type Status = "ready" | "checking" | "warning" | "blocked" | "error";

function statusOf(view: AppView): Status {
  if (view.workingTree === "unknown") return "error";
  if (!view.health.ok) return "blocked";
  if (view.workingTree === "dirty") return "warning";
  return "ready";
}

const BEHIND_SHOWN = 10;

const LABEL: Record<Status, string> = { ready: "Ready", checking: "Checking", warning: "Attention", blocked: "Blocked", error: "Unavailable" };

function Check_({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 px-4 py-3.5">
      <Icon className="size-4 shrink-0 text-secondary" strokeWidth={1.75} />
      <div className="min-w-0">
        <div className="text-xs text-muted-foreground">{label}</div>
        <div className="truncate text-sm">{value}</div>
      </div>
    </div>
  );
}

export function HealthCard({ view, footer, sync }: { view: AppView; footer?: ReactNode; sync?: ReactNode }) {
  const status = statusOf(view);
  const behind = view.health.behind ?? [];
  const tone = status === "ready" ? "ok" : status === "blocked" || status === "warning" ? "inverse" : "neutral";
  const Icon = status === "ready" ? Check : status === "blocked" || status === "warning" ? TriangleAlert : CircleDashed;
  return (
    <Panel>
      <PanelHeader title="Repository health" aside={<Badge tone={tone} className="gap-1"><Icon className="size-3" strokeWidth={2.5} />{LABEL[status]}</Badge>} />
      <div className="grid grid-cols-1 divide-y divide-border-subtle sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        <Check_ icon={CircleDashed} label="Pending changes" value={view.changes.length === 0 ? "None" : `${view.changes.length} ${view.changes.length === 1 ? "file" : "files"}`} />
        <Check_ icon={GitCommitHorizontal} label="Commits checked" value={String(view.health.checked_commits)} />
        <Check_ icon={ShieldCheck} label="Branch policy" value={view.health.ok ? "Valid" : `${view.health.problems.length} ${view.health.problems.length === 1 ? "problem" : "problems"}`} />
      </div>
      {view.health.problems.length > 0 && (
        <div className="space-y-3 border-t border-border px-4 py-3 text-sm">
          <ul className="space-y-1">
            {view.health.problems.map((p) => <li key={p} className="flex gap-2"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" strokeWidth={1.75} />{p}</li>)}
          </ul>
          <GitflowPromptButton projectId={view.projectId} registryId={view.registryId} />
        </div>
      )}
      {view.health.stable && (
        <div className="space-y-2 border-t border-border px-4 py-3 text-sm">
          {behind.length > 0 ? (
            <>
              <div className="flex gap-2 font-medium"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" strokeWidth={1.75} />develop behind {view.health.stable}: {behind.length} {behind.length === 1 ? "commit" : "commits"}</div>
              <ul className="space-y-0.5 pl-5 font-mono text-[13px] text-secondary">
                {behind.slice(0, BEHIND_SHOWN).map((m) => <li key={m.sha} className="truncate">{m.sha.slice(0, 7)} {m.subject}</li>)}
              </ul>
              {behind.length > BEHIND_SHOWN && <p className="pl-5 text-[13px] text-secondary">… and {behind.length - BEHIND_SHOWN} more</p>}
            </>
          ) : (
            <div className="text-secondary">develop holds every commit of <span className="font-mono">{view.health.stable}</span></div>
          )}
          {sync}
        </div>
      )}
      {footer}
      <div className="border-t border-border px-4 py-2.5 text-xs text-muted-foreground">Last check completed on <span className="font-mono">{view.branch || "—"}</span></div>
    </Panel>
  );
}
