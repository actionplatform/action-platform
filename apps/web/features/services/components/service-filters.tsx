"use client";

import { CATEGORY_LABELS, type ServiceCategory, isCategory } from "../model";
import { FilterBar } from "./filter-bar";

const ALL = "all";

export function ServiceFilters({ search, onSearch, category, onCategory, categories, dirty, onClear }: { search: string; onSearch: (value: string) => void; category: ServiceCategory | ""; onCategory: (value: ServiceCategory | "") => void; categories: ServiceCategory[]; dirty: boolean; onClear: () => void }) {
  return (
    <FilterBar
      search={search}
      onSearch={onSearch}
      placeholder="Search services..."
      searchLabel="Search services"
      selectLabel="Filter by category"
      value={category || ALL}
      onSelect={(v) => onCategory(isCategory(v) ? v : "")}
      options={[{ value: ALL, label: "All categories" }, ...categories.map((c) => ({ value: c, label: CATEGORY_LABELS[c] }))]}
      dirty={dirty}
      onClear={onClear}
    />
  );
}
