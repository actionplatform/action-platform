"use client";

import { Search, X } from "lucide-react";
import { useId } from "react";
import { Select } from "@/components/ui/select";
import type { HubScope } from "@/lib/api/hub";
import { cn } from "@/lib/utils";
import { SCOPE_LABEL, SORTS, type SortKey } from "./hub-item";

const field = "h-12 rounded-lg border border-border bg-background text-sm text-foreground md:h-11";

export function HubToolbar({ search, onSearch, scope, scopes, onScope, target, targets, onTarget, sort, onSort }: {
  search: string;
  onSearch: (v: string) => void;
  scope: HubScope | "all";
  scopes: HubScope[];
  onScope: (v: HubScope | "all") => void;
  target: string;
  targets: string[];
  onTarget: (v: string) => void;
  sort: SortKey;
  onSort: (v: SortKey) => void;
}) {
  const id = useId();

  return (
    <div className="mt-4 flex flex-col gap-3 md:mt-[26px] md:flex-row md:items-center">
      <label htmlFor={id} className="relative block flex-1">
        <span className="sr-only">Search packages</span>
        <Search aria-hidden className="pointer-events-none absolute left-3.5 top-1/2 size-[17px] -translate-y-1/2 text-muted-foreground" strokeWidth={1.75} />
        <input
          id={id}
          type="search"
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          placeholder="Search packages..."
          className={cn(field, "w-full pl-10 pr-11 placeholder:text-muted-foreground focus:border-border-hover focus:outline-none focus:ring-2 focus:ring-white/[0.06] [&::-webkit-search-cancel-button]:hidden")}
        />
        {search && (
          <button type="button" aria-label="Clear search" onClick={() => onSearch("")} className="absolute right-1 top-1/2 flex size-10 -translate-y-1/2 items-center justify-center rounded-md text-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
            <X aria-hidden className="size-4" strokeWidth={1.75} />
          </button>
        )}
      </label>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 md:flex">
        <Select
          aria-label="Filter by scope"
          size="lg"
          className="md:min-w-[160px]"
          value={scope}
          onChange={(v) => onScope(v as HubScope | "all")}
          options={[{ value: "all", label: "All scopes" }, ...scopes.map((s) => ({ value: s, label: SCOPE_LABEL[s] }))]}
        />
        <Select
          aria-label="Filter by target"
          size="lg"
          className="md:min-w-[160px]"
          value={target}
          onChange={onTarget}
          options={[{ value: "all", label: "All targets" }, ...targets.map((t) => ({ value: t, label: t }))]}
        />
        <Select
          aria-label="Sort by score"
          size="lg"
          className="md:min-w-[200px]"
          value={sort}
          onChange={(v) => onSort(v as SortKey)}
          options={SORTS.map((s) => ({ value: s.id, label: s.label }))}
        />
      </div>
    </div>
  );
}
