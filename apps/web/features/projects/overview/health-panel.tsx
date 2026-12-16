import { Layers } from "lucide-react";
import Link from "next/link";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { relativeTime } from "@/lib/time";
import type { ScopeHealthRow } from "@/lib/v1";
import { HealthBadge } from "@/features/scopes";

const link = "text-[13px] text-secondary hover:text-foreground focus-visible:outline-none focus-visible:text-foreground";

export function LiveHealthPanel({ rows, base }: { rows: ScopeHealthRow[]; base: string }) {
  return (
    <Panel>
      <PanelHeader title="Live health" aside={<Link href={`${base}/scopes`} className={link}>Scopes</Link>} />
      {rows.length === 0 ? (
        <EmptyState icon={Layers} title="No scopes registered" text="Scopes name where this app runs; a health check on each shows its state here." />
      ) : (
        <ul className="divide-y divide-border-subtle">
          {rows.map((r) => (
            <li key={r.name} className="flex items-center gap-3 px-4 py-2.5 text-sm">
              <span className="min-w-0 flex-1 truncate font-mono text-[13px]">{r.name}</span>
              <Link href={`${base}/scopes/${encodeURIComponent(r.name)}`} aria-label={`Health check of ${r.name}`} className="shrink-0"><HealthBadge state={r.state} /></Link>
              <span className="w-24 shrink-0 text-right text-[13px] text-secondary tabular-nums" suppressHydrationWarning>{r.checked_at ? relativeTime(r.checked_at) : "—"}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
