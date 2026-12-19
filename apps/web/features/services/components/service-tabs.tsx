"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type KeyboardEvent, type ReactNode, useRef } from "react";
import { cn } from "@/lib/utils";

export type ServiceTab = { id: string; label: string; href: string; count?: number };

export function activeTab(tabs: readonly ServiceTab[], pathname: string): string {
  const exact = tabs.find((t) => t.href === pathname);

  if (exact) return exact.id;

  const nested = tabs.filter((t) => pathname.startsWith(`${t.href}/`)).sort((a, b) => b.href.length - a.href.length)[0];

  return (nested ?? tabs[0]).id;
}

export function ServiceTabs({ label, tabs, children }: { label: string; tabs: readonly ServiceTab[]; children: ReactNode }) {
  const pathname = usePathname();
  const active = activeTab(tabs, pathname);
  const list = useRef<HTMLUListElement>(null);

  const move = (e: KeyboardEvent<HTMLUListElement>) => {
    const keys: Record<string, (index: number, last: number) => number> = {
      ArrowRight: (i, last) => (i >= last ? 0 : i + 1),
      ArrowLeft: (i, last) => (i <= 0 ? last : i - 1),
      Home: () => 0,
      End: (_, last) => last,
    };
    const next = keys[e.key];
    const links = Array.from(list.current?.querySelectorAll<HTMLAnchorElement>("a[role='tab']") ?? []);
    const index = links.findIndex((l) => l === document.activeElement);

    if (!next || index < 0) return;

    e.preventDefault();
    links[next(index, links.length - 1)]?.focus();
  };

  return (
    <>
      <nav aria-label={label} className="-mx-4 overflow-x-auto border-b border-border px-4 md:mx-0 md:px-0">
        <ul ref={list} role="tablist" onKeyDown={move} className="flex min-w-max gap-1">
          {tabs.map((tab) => {
            const on = tab.id === active;

            return (
              <li key={tab.id} role="presentation" className="shrink-0">
                <Link
                  id={`tab-${tab.id}`}
                  href={tab.href}
                  role="tab"
                  aria-selected={on}
                  aria-controls="service-tabpanel"
                  tabIndex={on ? 0 : -1}
                  className={cn("-mb-px flex h-11 items-center gap-1.5 whitespace-nowrap rounded-t-sm border-b-2 px-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground motion-reduce:transition-none", on ? "border-foreground text-foreground" : "border-transparent text-secondary hover:text-foreground")}
                >
                  {tab.label}
                  {tab.count !== undefined && <span className="tabular-nums">({tab.count})</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div id="service-tabpanel" role="tabpanel" aria-labelledby={`tab-${active}`} className="min-w-0 space-y-4">{children}</div>
    </>
  );
}
