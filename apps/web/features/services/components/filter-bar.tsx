"use client";

import { Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, type SelectOption } from "@/components/ui/select";

export function FilterBar({ search, onSearch, placeholder, searchLabel, select, selectLabel, value, options, onSelect, dirty, onClear }: { search: string; onSearch: (value: string) => void; placeholder: string; searchLabel: string; select?: boolean; selectLabel: string; value: string; options: SelectOption[]; onSelect: (value: string) => void; dirty: boolean; onClear: () => void }) {
  return (
    <div role="search" className="flex flex-col gap-3 sm:flex-row sm:items-center">
      <div className="relative min-w-0 flex-1">
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" strokeWidth={1.75} />
        <Input type="search" value={search} onChange={(e) => onSearch(e.target.value)} placeholder={placeholder} aria-label={searchLabel} autoComplete="off" spellCheck={false} className="h-10 pl-9" />
      </div>
      <div className="flex items-center gap-2">
        {select !== false && <Select size="lg" className="w-full sm:w-52" aria-label={selectLabel} value={value} onChange={onSelect} options={options} />}
        {dirty && (
          <Button variant="ghost" size="icon" className="size-10 shrink-0" aria-label="Clear filters" title="Clear filters" onClick={onClear}>
            <X className="size-4" strokeWidth={1.75} />
          </Button>
        )}
      </div>
    </div>
  );
}
