"use client";

import { useSearchParams } from "next/navigation";
import { type Paged, clampPage, pageQuery, paginate } from "./page";

export function usePaged<T>(items: T[], key = "", fallback?: number): Paged<T> {
  const params = useSearchParams();
  const query = pageQuery(Object.fromEntries(params.entries()), key, fallback);

  return paginate(items, clampPage(query, items.length));
}
