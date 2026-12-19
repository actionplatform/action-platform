"use client";

import { ScrollText } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import { Cell, DataTable } from "@/components/ui/data-table";
import { useResetPage } from "@/lib/use-page-reset";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import type { SecretAccessRow } from "@/lib/v1";
import { FilterBar } from "../components/filter-bar";
import { useSearchAndPick } from "../hooks/use-url-filters";
import { filterLog } from "./catalog";

const ALL = "all";

export function AccessLogTable({ rows }: { rows: SecretAccessRow[] }) {
  const params = useSearchParams();
  const { search, setSearch, pick, setPick, query, dirty, clear } = useSearchAndPick(params.get("q") ?? "", params.get("outcome") ?? "", "outcome");
  const filtered = useMemo(() => filterLog(rows, query, pick), [rows, query, pick]);
  const page = usePaged(filtered);

  useResetPage("", query, pick);

  return (
    <div className="space-y-4">
      {rows.length > 0 && (
        <FilterBar
          search={search}
          onSearch={setSearch}
          placeholder="Search by secret, scope or action..."
          searchLabel="Search the access log"
          selectLabel="Filter by status"
          value={pick || ALL}
          onSelect={(v) => setPick(v === ALL ? "" : v)}
          options={[{ value: ALL, label: "All statuses" }, { value: "ok", label: "Succeeded" }, { value: "failed", label: "Failed" }]}
          dirty={dirty}
          onClear={clear}
        />
      )}
      <DataTable
        headless
        title="Access log"
        rows={page.items}
        paging={page}
        rowKey={(r) => r.id}
        noun={["entry", "entries"]}
        empty={rows.length === 0 ? { icon: ScrollText, title: "Nothing written yet", text: "Every write to the app's secrets shows up here, newest first." } : { icon: ScrollText, title: "No entries found", text: "Nothing matches the search and status." }}
        columns={[
          { key: "when", label: "Date", width: 14, render: (r) => <Cell muted title={new Date(r.created_at).toLocaleString()}>{relativeTime(r.created_at)}</Cell> },
          { key: "actor", label: "Actor", width: 14, hideBelow: "lg", render: (r) => <Cell mono muted>{r.actor_id ?? "platform"}</Cell> },
          { key: "action", label: "Action", width: 14, render: (r) => <Cell>{r.action}{r.version ? ` · v${r.version}` : ""}</Cell> },
          { key: "secret", label: "Resource", width: 24, render: (r) => <Cell mono className="font-medium">{r.name}</Cell> },
          { key: "scope", label: "Scope", width: 16, hideBelow: "md", render: (r) => <Cell mono muted>{r.scope}</Cell> },
          { key: "outcome", label: "Status", width: 12, render: (r) => <Badge tone={r.outcome === "failed" ? "danger" : "success"} title={r.detail || undefined}>{r.outcome === "failed" ? "failed" : "succeeded"}</Badge> },
        ]}
      />
    </div>
  );
}
