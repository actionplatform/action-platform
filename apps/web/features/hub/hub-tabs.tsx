"use client";

import { cn } from "@/lib/utils";
import { KIND_TABS, type KindTab } from "./hub-item";

export function HubTabs({ counts, active, onChange }: { counts: Record<KindTab, number>; active: KindTab; onChange: (id: KindTab) => void }) {
  return (
    <div role="tablist" aria-label="Package kinds" className="mt-3 flex gap-2 overflow-x-auto pb-1 [-ms-overflow-style:none] [scrollbar-width:none] md:mt-4 [&::-webkit-scrollbar]:hidden">
      {KIND_TABS.map((t) => {
        const selected = t.id === active;

        return (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={selected}
            onClick={() => onChange(t.id)}
            className={cn(
              "flex h-10 shrink-0 items-center gap-2 whitespace-nowrap rounded-[7px] border px-3.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground md:h-[38px]",
              selected ? "border-foreground bg-foreground text-primary-foreground" : "border-border text-secondary hover:border-border-hover hover:text-foreground",
            )}
          >
            {t.label}
            <span className={cn("rounded-full px-1.5 text-xs tabular-nums", selected ? "bg-black/10 text-primary-foreground" : "bg-surface-hover text-muted-foreground")}>{counts[t.id]}</span>
          </button>
        );
      })}
    </div>
  );
}
