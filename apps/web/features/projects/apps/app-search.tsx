"use client";

import { Search, X } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { SEARCH_KEY } from "./filter";

export const SEARCH_DEBOUNCE_MS = 250;

export function useAppQuery(pageKey = "apps") {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const query = (params.get(SEARCH_KEY) ?? "").trim();
  const setQuery = useCallback((next: string) => {
    const q = new URLSearchParams(params.toString());
    const value = next.trim();
    if (value) q.set(SEARCH_KEY, value);
    else q.delete(SEARCH_KEY);
    q.delete(`${pageKey}_page`);
    const search = q.toString();
    router.replace(search ? `${pathname}?${search}` : pathname, { scroll: false });
  }, [params, pathname, pageKey, router]);
  return { query, setQuery };
}

export function AppSearch({ pageKey = "apps" }: { pageKey?: string }) {
  const { query, setQuery } = useAppQuery(pageKey);
  const [value, setValue] = useState(query);
  const [synced, setSynced] = useState(query);
  const [sent, setSent] = useState<string | null>(null);
  if (query !== synced) {
    setSynced(query);
    if (query === sent) setSent(null);
    else if (query !== value.trim()) setValue(query);
  }

  useEffect(() => {
    const next = value.trim();
    if (next === query) return;
    const timer = setTimeout(() => {
      setSent(next);
      setQuery(next);
    }, SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [value, query, setQuery]);

  const clear = () => {
    setValue("");
    if (query) {
      setSent("");
      setQuery("");
    }
  };

  return (
    <div className="relative w-full sm:w-64">
      <Search aria-hidden className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" strokeWidth={1.75} />
      <Input
        type="search"
        aria-label="Search apps"
        placeholder="Search apps"
        autoComplete="off"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape" && value) {
            e.preventDefault();
            clear();
          }
        }}
        className="h-9 pl-8 pr-8 sm:h-8 [&::-webkit-search-cancel-button]:hidden"
      />
      {value && (
        <button type="button" aria-label="Clear search" onClick={clear} className="absolute right-1 top-1/2 flex size-6 -translate-y-1/2 items-center justify-center rounded-sm text-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
          <X className="size-3.5" strokeWidth={1.75} />
        </button>
      )}
    </div>
  );
}
