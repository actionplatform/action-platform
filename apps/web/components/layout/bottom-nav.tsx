"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { barItems, pageActive } from "./nav";
import { useScope } from "./scope";

const cell = "mx-1 my-1.5 flex h-[64px] min-h-11 w-[calc(100%-8px)] flex-col items-center justify-center gap-1.5 rounded-lg text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

export function BottomNav() {
  const pathname = usePathname();
  const { scope, project, navOpen, setNavOpen } = useScope();
  const items = barItems(pathname, { scope, project });

  return (
    <nav aria-label="Main" className="md:hidden fixed inset-x-0 bottom-0 z-30 border-t border-border bg-sidebar pb-[env(safe-area-inset-bottom)]">
      <ul className="grid h-[76px]" style={{ gridTemplateColumns: `repeat(${items.length + 1}, minmax(0, 1fr))` }}>
        {items.map(({ href, label, icon: Icon, exact }) => {
          const active = pageActive(pathname, href, exact);

          return (
            <li key={href} className="min-w-0">
              <Link href={href} aria-current={active ? "page" : undefined} className={cn(cell, active ? "bg-surface-selected text-foreground" : "text-secondary hover:text-foreground")}>
                <Icon className="size-5" strokeWidth={1.75} />
                <span className="max-w-full truncate px-0.5">{label}</span>
              </Link>
            </li>
          );
        })}
        <li className="min-w-0">
          <button type="button" aria-label="More" aria-haspopup="dialog" aria-expanded={navOpen} aria-controls="mobile-nav" onClick={() => setNavOpen(true)} className={cn(cell, "text-secondary hover:text-foreground")}>
            <Menu className="size-5" strokeWidth={1.75} />
            <span>More</span>
          </button>
        </li>
      </ul>
    </nav>
  );
}
