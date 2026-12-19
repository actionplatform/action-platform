"use client";

import { useCallback, useEffect, useState } from "react";
import { useDebouncedValue } from "./use-debounced-value";

export function useSearchAndPick(initialSearch: string, initialPick: string, pickKey: string) {
  const [search, setSearch] = useState(initialSearch);
  const [pick, setPick] = useState(initialPick);
  const query = useDebouncedValue(search);

  useEffect(() => {
    const url = new URL(window.location.href);
    const wanted = new Map([["q", query.trim()], [pickKey, pick]]);

    for (const [key, value] of wanted) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }

    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
  }, [query, pick, pickKey]);

  const clear = useCallback(() => {
    setSearch("");
    setPick("");
  }, []);

  return { search, setSearch, pick, setPick, query, dirty: search !== "" || pick !== "", clear };
}
