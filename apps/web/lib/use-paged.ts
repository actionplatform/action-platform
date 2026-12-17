"use client";

import { useSearchParams } from "next/navigation";
import { type Paged, pageQuery, paginate } from "./page";

export function usePaged<T>(items: T[], key = "", fallback?: number): Paged<T> {
  const params = useSearchParams();
  const query = pageQuery(Object.fromEntries(params.entries()), key, fallback);
  const last = Math.max(1, Math.ceil(items.length / query.per));

  return paginate(items, { ...query, page: Math.min(query.page, last) });
}
