"use client";

import { useSearchParams } from "next/navigation";
import { type Paged, pageQuery, paginate } from "./page";

export function usePaged<T>(items: T[], key = "", fallback?: number): Paged<T> {
  const params = useSearchParams();
  return paginate(items, pageQuery(Object.fromEntries(params.entries()), key, fallback));
}
