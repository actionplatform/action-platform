"use client";

import { ScrollText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Cell, DataTable } from "@/components/ui/data-table";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import type { SecretAccessRow } from "@/lib/v1";

export function AccessLogTable({ rows }: { rows: SecretAccessRow[] }) {
  const page = usePaged(rows);

  return (
    <DataTable
      title="Access log"
      description="Every write to the app's secrets, newest first."
      rows={page.items}
      paging={page}
      rowKey={(r) => r.id}
      noun={["entry", "entries"]}
      empty={{ icon: ScrollText, title: "Nothing written yet" }}
      columns={[
        { key: "secret", label: "Secret", width: 26, render: (r) => <Cell mono className="font-medium">{r.name}</Cell> },
        { key: "action", label: "Action", width: 16, render: (r) => <Cell>{r.action}{r.version ? ` · v${r.version}` : ""}</Cell> },
        { key: "outcome", label: "Outcome", width: 14, render: (r) => <Badge tone={r.outcome === "failed" ? "danger" : "success"} title={r.detail || undefined}>{r.outcome}</Badge> },
        { key: "scope", label: "Scope", width: 16, hideBelow: "md", render: (r) => <Cell mono muted>{r.scope}</Cell> },
        { key: "when", label: "When", width: 16, hideBelow: "md", render: (r) => <Cell muted>{relativeTime(r.created_at)}</Cell> },
      ]}
    />
  );
}
