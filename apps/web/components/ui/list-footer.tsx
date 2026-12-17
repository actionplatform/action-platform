"use client";

import type { PageState } from "./data-table";
import { PER_PAGE, PageFooter } from "./data-table";

type Props = { paging: PageState; shown: number; noun: [string, string]; pageKey?: string; sizes?: readonly number[]; framed?: boolean };

export function ListFooter({ paging, shown, noun, pageKey, sizes = PER_PAGE, framed = false }: Props) {
  if (paging.total <= Math.min(paging.per, sizes[0])) return null;

  const footer = <PageFooter paging={paging} shown={shown} noun={noun} pageKey={pageKey} sizes={sizes} />;

  return framed ? <div className="sticky bottom-[calc(76px+env(safe-area-inset-bottom))] z-10 mt-3 overflow-hidden rounded-lg border border-border bg-surface md:bottom-2">{footer}</div> : footer;
}
