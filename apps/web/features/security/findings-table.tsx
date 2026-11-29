"use client";

import { ShieldCheck } from "lucide-react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { DataTable, type PageState } from "@/components/ui/data-table";
import { relativeTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { RiskAcceptedTag } from "./detail-panel";
import { appsLabel, key, runningIn, statusLabel, versionLabel } from "./format";
import { SeverityBadge } from "./severity-badge";
import type { Filter, Finding } from "./types";

const FILTER_LABEL: Record<Filter, string> = { all: "All", prod: "In production", fixable: "Fix available", fixed: "Fixed" };

function FilterTabs({ active, counts }: { active: Filter; counts: Record<Filter, number> }) {
  const pathname = usePathname();
  const params = useSearchParams();
  const href = (f: Filter) => {
    const q = new URLSearchParams(params.toString());
    q.delete("page");
    if (f === "all") q.delete("filter"); else q.set("filter", f);
    const s = q.toString();
    return s ? `${pathname}?${s}` : pathname;
  };
  return (
    <div role="group" aria-label="Filter" className="flex flex-wrap gap-1.5">
      {(Object.keys(FILTER_LABEL) as Filter[]).map((f) => (
        <Link
          key={f}
          href={href(f)}
          scroll={false}
          aria-pressed={f === active}
          className={cn("inline-flex items-center whitespace-nowrap rounded-full border px-3 text-[13px] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", f === active ? "border-foreground bg-foreground font-medium text-primary-foreground" : "border-border text-secondary hover:border-border-hover hover:text-foreground")}
        >
          {FILTER_LABEL[f]} · {counts[f]}
        </Link>
      ))}
    </div>
  );
}

export function FindingsTable({ items, paging, filter, counts, selected, onSelect }: { items: Finding[]; paging: PageState; filter: Filter; counts: Record<Filter, number>; selected: string | null; onSelect: (f: Finding) => void }) {
  const offset = (paging.page - 1) * paging.per;
  return (
    <DataTable
      title="Fix first"
      rows={items}
      paging={paging}
      rowKey={key}
      noun={["vulnerability", "vulnerabilities"]}
      action={<FilterTabs active={filter} counts={counts} />}
      empty={{ icon: ShieldCheck, title: "Nothing matches this filter", text: "Pick another filter to see the rest." }}
      rowClassName={(f) => (key(f) === selected ? "bg-surface-selected" : undefined)}
      onRowSelect={onSelect}
      columns={[
        {
          key: "vulnerability",
          label: "Vulnerability",
          width: 30,
          render: (f, i) => (
            <button type="button" onClick={() => onSelect(f)} aria-current={key(f) === selected ? "true" : undefined} className="flex w-full min-w-0 flex-col gap-0.5 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
              <span className="truncate font-medium"><span className="mr-2 font-mono text-xs text-muted-foreground">{String(offset + i + 1).padStart(2, "0")}</span>{f.package} <span className="font-normal text-secondary">{versionLabel(f)}</span></span>
              <span className="truncate font-mono text-xs text-secondary">{f.id} · {f.direct ? "direct" : "transitive"}{f.scope === "dev" ? " · dev only" : ""}</span>
              {f.status && f.status !== "open" && <span className="text-xs text-secondary">{statusLabel(f)}</span>}
              {f.accepted_risk && <RiskAcceptedTag until={f.accepted_risk.until} />}
            </button>
          ),
        },
        { key: "severity", label: "Severity", width: 11, render: (f) => <SeverityBadge severity={f.severity} /> },
        { key: "apps", label: "Apps", width: 17, render: (f) => <span className="block truncate">{appsLabel(f)}</span> },
        { key: "running", label: "Running in", width: 15, render: (f) => (f.in_production ? <Badge tone="inverse" className="max-w-full truncate">{runningIn(f)}</Badge> : <Badge className="max-w-full truncate">{runningIn(f)}</Badge>) },
        { key: "fix", label: "Fix", width: 15, render: (f) => <span className={cn("block truncate font-mono text-xs", !f.fixed_in && "text-muted-foreground")}>{f.fixed_in ?? "none compatible"}</span> },
        { key: "open", label: "Open", width: 12, render: (f) => <span suppressHydrationWarning className="block truncate text-secondary">{relativeTime(f.first_seen).replace(/ ago$/, "")}</span> },
      ]}
    />
  );
}
