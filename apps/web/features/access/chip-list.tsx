"use client";

import { Badge } from "@/components/ui/badge";
import { ListFooter } from "@/components/ui/list-footer";
import { usePaged } from "@/lib/use-paged";

export function ChipList({ id, title, items }: { id: string; title: string; items: string[] }) {
  const page = usePaged(items, id);

  if (items.length === 0) return null;

  return (
    <div>
      <div className="text-xs text-secondary">{title} ({items.length})</div>
      <ul className="mt-1 flex flex-wrap gap-1.5">
        {page.items.map((item) => <li key={item}><Badge className="font-mono">{item}</Badge></li>)}
      </ul>
      <ListFooter paging={page} shown={page.items.length} noun={["account", "accounts"]} pageKey={id} />
    </div>
  );
}
