"use client";

import { PageFooter, PER_PAGE } from "@/components/ui/data-table";
import type { Paged } from "@/lib/page";

type Props<T> = { page: Paged<T>; noun: [string, string]; pageKey: string; sizes?: readonly number[] };

export function LivePager<T>({ page, noun, pageKey, sizes = PER_PAGE }: Props<T>) {
  if (page.total <= sizes[0]) return null;

  return <PageFooter paging={page} noun={noun} pageKey={pageKey} sizes={sizes} shown={page.items.length} />;
}
