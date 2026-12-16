"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { PageFooter } from "@/components/ui/data-table";
import type { HubItemRow, HubScope } from "@/lib/api/hub";
import { CARD_PER, CARD_PER_PAGE } from "@/lib/page";
import { usePaged } from "@/lib/use-paged";
import { HubCard } from "./hub-card";
import { HubNoneState, HubNoResults } from "./hub-empty-state";
import { countByKind, filterItems, type KindTab, listTitle, scopesOf, type SortKey, sortItems, targetsOf } from "./hub-item";
import { HubTabs } from "./hub-tabs";
import { HubToolbar } from "./hub-toolbar";

const PAGE_KEY = "hub";
const KINDS: KindTab[] = ["all", "skill", "plugin", "asset"];
const SORT_KEYS: SortKey[] = ["score-desc", "score-asc", "name"];

function kindParam(value: string | null): KindTab {
  return KINDS.find((k) => k === value) ?? "all";
}

function sortParam(value: string | null): SortKey {
  return SORT_KEYS.find((k) => k === value) ?? "score-desc";
}

export function HubCatalog({ items, actions }: { items: HubItemRow[]; actions?: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  const [search, setSearch] = useState(params.get("q") ?? "");
  const [kind, setKind] = useState<KindTab>(kindParam(params.get("kind")));
  const [scope, setScope] = useState<HubScope | "all">((params.get("scope") as HubScope | null) ?? "all");
  const [target, setTarget] = useState(params.get("target") ?? "all");
  const [sort, setSort] = useState<SortKey>(sortParam(params.get("sort")));

  useEffect(() => {
    const next = new URLSearchParams(params.toString());
    const wanted: Record<string, string> = {};

    if (search.trim()) wanted.q = search.trim();

    if (kind !== "all") wanted.kind = kind;

    if (scope !== "all") wanted.scope = scope;

    if (target !== "all") wanted.target = target;

    if (sort !== "score-desc") wanted.sort = sort;

    const filtered = ["q", "kind", "scope", "target", "sort"].some((k) => (wanted[k] ?? null) !== params.get(k));

    for (const k of ["q", "kind", "scope", "target", "sort"]) {
      if (wanted[k] === undefined) next.delete(k);
      else next.set(k, wanted[k]);
    }

    if (filtered) next.delete(`${PAGE_KEY}_page`);

    const query = next.toString();

    if (query !== params.toString()) router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }, [search, kind, scope, target, sort, pathname, router, params]);

  const counts = useMemo(() => countByKind(items), [items]);
  const targets = useMemo(() => targetsOf(items), [items]);
  const scopes = useMemo(() => scopesOf(items), [items]);

  const visible = useMemo(() => sortItems(filterItems(items, { kind, q: search, scope, target }), sort), [items, kind, search, scope, target, sort]);
  const page = usePaged(visible, PAGE_KEY, CARD_PER);

  const clear = () => {
    setSearch("");
    setKind("all");
    setScope("all");
    setTarget("all");
  };

  return (
    <>
      <PageHeader
        title="Registry"
        badge={<Badge className="h-6 bg-surface px-2 text-xs font-medium md:h-[26px] md:px-2.5">{items.length}<span className="hidden md:inline">&nbsp;{items.length === 1 ? "package" : "packages"}</span></Badge>}
        description="Skills, plugins and assets your organization publishes, scored for quality and ready to install."
        shortDescription="What your organization publishes."
        actions={actions}
      />

      {items.length === 0 ? (
        <HubNoneState />
      ) : (
        <>
          <HubToolbar search={search} onSearch={setSearch} scope={scope} scopes={scopes} onScope={setScope} target={target} targets={targets} onTarget={setTarget} sort={sort} onSort={setSort} />
          <HubTabs counts={counts} active={kind} onChange={setKind} />

          <div className="mt-[22px] mb-3.5 flex items-center justify-between">
            <h2 className="text-sm font-semibold">{listTitle(kind)}</h2>
            <p role="status" aria-live="polite" className="text-[13px] text-secondary">{visible.length} {visible.length === 1 ? "result" : "results"}</p>
          </div>

          {visible.length === 0 ? (
            <HubNoResults onClear={clear} />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {page.items.map((item) => <HubCard key={item.id} item={item} />)}
              </div>
              <div className="mt-4 overflow-hidden rounded-lg border border-border bg-surface">
                <PageFooter paging={page} noun={["package", "packages"]} pageKey={PAGE_KEY} sizes={CARD_PER_PAGE} shown={page.items.length} />
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
