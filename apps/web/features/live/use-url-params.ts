"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";

export type Params = Record<string, string | null>;

export function useUrlParams(keys: string[]): [Params, (patch: Params) => void] {
  const search = useSearchParams();
  const [values, setValues] = useState<Params>(() => Object.fromEntries(keys.map((k) => [k, search.get(k)])));

  const set = useCallback((patch: Params) => {
    setValues((current) => ({ ...current, ...patch }));

    const url = new URL(window.location.href);

    for (const [key, value] of Object.entries(patch)) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }

    window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
  }, []);

  return [values, set];
}
