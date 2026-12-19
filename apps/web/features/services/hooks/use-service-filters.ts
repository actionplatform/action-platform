"use client";

import { useCallback, useEffect, useState } from "react";
import { NO_FILTERS, type ServiceCategory, type ServiceFilters } from "../model";
import { useDebouncedValue } from "./use-debounced-value";

export function useServiceFilters(initial: ServiceFilters = NO_FILTERS) {
  const [search, setSearch] = useState(initial.query);
  const [category, setCategory] = useState<ServiceCategory | "">(initial.category);
  const query = useDebouncedValue(search);

  useEffect(() => {
    const url = new URL(window.location.href);

    if (query.trim()) url.searchParams.set("q", query.trim());
    else url.searchParams.delete("q");

    if (category) url.searchParams.set("category", category);
    else url.searchParams.delete("category");

    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
  }, [query, category]);

  const clear = useCallback(() => {
    setSearch("");
    setCategory("");
  }, []);

  return {
    search,
    setSearch,
    category,
    setCategory,
    filters: { query, category } satisfies ServiceFilters,
    dirty: search !== "" || category !== "",
    clear,
  };
}
