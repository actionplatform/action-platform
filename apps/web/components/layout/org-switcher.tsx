"use client";

import { ChevronsUpDown } from "lucide-react";
import type { Ref } from "react";
import type { Org } from "@/lib/types";
import { cn } from "@/lib/utils";
import { OrgAvatar } from "./org-avatar";

type Props = { org: Org; onOpen: () => void; compact?: boolean; open?: boolean; ref?: Ref<HTMLButtonElement> };

const focus = "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

export function OrgSwitcher({ org, onOpen, compact = false, open = false, ref }: Props) {
  if (compact) {
    return (
      <button
        ref={ref}
        type="button"
        onClick={onOpen}
        aria-label={`Organization: ${org.name}`}
        aria-haspopup="true"
        aria-expanded={open}
        title={org.name}
        className={cn("flex size-10 items-center justify-center rounded-[10px] transition-colors hover:bg-surface-hover", focus)}
      >
        <OrgAvatar name={org.name} className="size-[30px]" />
      </button>
    );
  }

  return (
    <button
      ref={ref}
      type="button"
      onClick={onOpen}
      aria-haspopup="true"
      aria-expanded={open}
      title={org.name}
      className={cn("flex h-11 w-full items-center gap-2.5 rounded-[7px] px-2 text-left text-sm transition-colors hover:bg-surface-hover", focus)}
    >
      <OrgAvatar name={org.name} className="size-[30px]" />
      <span className="min-w-0 flex-1 truncate font-medium">{org.name}</span>
      <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
    </button>
  );
}
