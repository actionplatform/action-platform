"use client";

import { Boxes } from "lucide-react";
import { Cell, DataTable } from "@/components/ui/data-table";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";
import { sourcesLabel } from "./format";
import type { AppSecurity } from "./types";

function Count({ n, strong }: { n: number; strong: string }) {
  return <span className={cn("block font-mono", n > 0 ? cn("font-semibold", strong) : "text-muted-foreground/60")}>{n}</span>;
}

export function ByAppTable({ apps }: { apps: AppSecurity[] }) {
  const page = usePaged(apps, "apps");

  return (
    <DataTable
      title="By app"
      rows={page.items}
      paging={page}
      pageKey="apps"
      rowKey={(a) => a.app_id}
      noun={["app", "apps"]}
      empty={{ icon: Boxes, title: "No apps scanned yet", text: "Scan the project to see its vulnerabilities per app." }}
      columns={[
        {
          key: "app",
          label: "App",
          width: 26,
          render: (a) => (
            <>
              <span className="block truncate font-medium">{a.name}</span>
              {a.error ? (
                <span title={a.error} className="block truncate text-xs text-muted-foreground">Scan problem: {a.error}</span>
              ) : a.scanned_at ? (
                <span suppressHydrationWarning className="block truncate text-xs text-muted-foreground">Scanned {relativeTime(a.scanned_at)}</span>
              ) : null}
            </>
          ),
        },
        { key: "critical", label: "Critical", width: 9, numeric: true, render: (a) => <Count n={a.critical} strong="text-foreground" /> },
        { key: "high", label: "High", width: 9, numeric: true, render: (a) => <Count n={a.high} strong="text-foreground/85" /> },
        { key: "medium", label: "Medium", width: 9, numeric: true, hideBelow: "md", render: (a) => <Count n={a.medium} strong="text-foreground/70" /> },
        { key: "low", label: "Low", width: 9, numeric: true, hideBelow: "md", render: (a) => <Count n={a.low} strong="text-foreground/55" /> },
        { key: "production", label: "Production", width: 18, render: (a) => <Cell mono>{a.production ? `${a.production.scope} v${(a.production.version ?? "").replace(/^v/, "")}` : <span className="text-muted-foreground">not deployed</span>}</Cell> },
        { key: "sources", label: "Sources", width: 20, hideBelow: "lg", render: (a) => <Cell muted>{sourcesLabel(a.sources)}</Cell> },
      ]}
    />
  );
}
