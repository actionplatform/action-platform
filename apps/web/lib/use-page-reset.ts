"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

export function useResetPage(key: string, ...deps: unknown[]) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const seen = useRef<unknown[] | null>(null);
  const pageKey = key ? `${key}_page` : "page";

  useEffect(() => {
    const before = seen.current;
    seen.current = deps;

    if (before === null || before.every((d, i) => Object.is(d, deps[i]))) return;

    if (!params.has(pageKey)) return;

    const next = new URLSearchParams(params.toString());
    next.delete(pageKey);
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}
