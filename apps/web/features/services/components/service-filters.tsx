"use client";

import { Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { CATEGORY_LABELS, type ServiceCategory, isCategory } from "../model";

const ALL = "all";

export function ServiceFilters({ search, onSearch, category, onCategory, categories, dirty, onClear }: { search: string; onSearch: (value: string) => void; category: ServiceCategory | ""; onCategory: (value: ServiceCategory | "") => void; categories: ServiceCategory[]; dirty: boolean; onClear: () => void }) {
  return (
    <div role="search" className="flex flex-col gap-3 sm:flex-row sm:items-center">
      <div className="relative min-w-0 flex-1">
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" strokeWidth={1.75} />
        <Input type="search" value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Search services..." aria-label="Search services" autoComplete="off" spellCheck={false} className="h-10 pl-9" />
      </div>
      <div className="flex items-center gap-2">
        <Select
          size="lg"
          className="w-full sm:w-52"
          aria-label="Filter by category"
          value={category || ALL}
          onChange={(v) => onCategory(isCategory(v) ? v : "")}
          options={[{ value: ALL, label: "All categories" }, ...categories.map((c) => ({ value: c, label: CATEGORY_LABELS[c] }))]}
        />
        {dirty && (
          <Button variant="ghost" size="icon" className="size-10 shrink-0" aria-label="Clear filters" title="Clear filters" onClick={onClear}>
            <X className="size-4" strokeWidth={1.75} />
          </Button>
        )}
      </div>
    </div>
  );
}
