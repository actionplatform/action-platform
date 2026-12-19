"use client";

import { ArrowLeft, Check, Plus, Search, X } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { type KeyboardEvent, useEffect, useMemo, useRef, useState, useTransition } from "react";
import { switchOrganization } from "@/app/(app)/actions";
import { Input } from "@/components/ui/input";
import type { Org } from "@/lib/types";
import { cn } from "@/lib/utils";
import { INPUT, filterOrgs, moveIndex } from "./org-filter";
import { OrgAvatar } from "./org-avatar";
import { useScope } from "./scope";

const STAYS = ["/dashboard"];

const focus = "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

type Props = { org: Org; orgs: Org[]; open: boolean; onClose: () => void; onSwitched?: () => void };

export function OrgPanel({ org, orgs, open, onClose, onSwitched }: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const { switchingTo, setSwitchingTo } = useScope();
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const input = useRef<HTMLInputElement>(null);
  const rows = useRef<(HTMLButtonElement | null)[]>([]);
  const visible = useMemo(() => filterOrgs(orgs, query), [orgs, query]);
  const busy = pending || switchingTo !== null;

  useEffect(() => {
    if (switchingTo === org.id) setSwitchingTo(null);
  }, [org.id, switchingTo, setSwitchingTo]);

  useEffect(() => {
    if (open) {
      input.current?.focus();
      return;
    }

    setQuery("");
    setError(null);
  }, [open]);

  const focusAt = (index: number) => {
    if (index === INPUT) input.current?.focus();
    else rows.current[index]?.focus();
  };

  const choose = (id: string) => {
    if (busy) return;

    if (id === org.id) {
      onClose();
      return;
    }

    const next = STAYS.includes(pathname) ? pathname : "/projects";
    setError(null);
    setSwitchingTo(id);

    start(async () => {
      try {
        await switchOrganization(id);
      } catch {
        setSwitchingTo(null);
        setError("Could not switch organization. Try again.");
        return;
      }

      router.push(next);
      router.refresh();
      onClose();
      onSwitched?.();
    });
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      onClose();
      return;
    }

    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;

    e.preventDefault();
    const current = rows.current.findIndex((r) => r === document.activeElement);
    focusAt(moveIndex(current, e.key, visible.length));
  };

  const onInputKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && visible.length > 0) {
      e.preventDefault();
      choose(visible[0].id);
    }
  };

  return (
    <div role="region" aria-label="Organizations" onKeyDown={onKeyDown} className="flex h-full flex-col">
      <div className="flex h-11 shrink-0 items-center gap-2 px-3">
        <button type="button" aria-label="Back to menu" onClick={onClose} className={cn("flex size-9 items-center justify-center rounded-[7px] text-secondary transition-colors hover:bg-surface-hover hover:text-foreground", focus)}>
          <ArrowLeft className="size-[18px]" strokeWidth={1.75} aria-hidden="true" />
        </button>
        <h2 className="text-sm font-semibold">Organizations</h2>
      </div>

      <div className="shrink-0 px-3 pb-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
          <Input
            ref={input}
            type="text"
            role="searchbox"
            aria-label="Search organizations"
            placeholder="Search organizations..."
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onInputKeyDown}
            className="pl-8 pr-8 text-[13px]"
          />
          {query && (
            <button type="button" aria-label="Clear search" onClick={() => { setQuery(""); input.current?.focus(); }} className={cn("absolute right-1 top-1/2 flex size-7 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground hover:text-foreground", focus)}>
              <X className="size-4" strokeWidth={1.75} aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      {error && <p role="alert" className="shrink-0 px-5 pb-2 text-xs text-status-bad">{error}</p>}

      <ul aria-label="Organizations" className="min-h-0 flex-1 overflow-y-auto px-3 pb-1">
        {visible.map((o, i) => {
          const active = o.id === org.id;
          const loading = switchingTo === o.id;

          return (
            <li key={o.id}>
              <button
                ref={(el) => { rows.current[i] = el; }}
                type="button"
                title={o.name}
                aria-current={active ? "true" : undefined}
                aria-busy={loading || undefined}
                aria-disabled={busy && !loading ? true : undefined}
                onClick={() => choose(o.id)}
                className={cn("flex h-11 w-full items-center gap-2.5 rounded-[7px] px-2 text-left text-sm transition-colors", focus, active ? "bg-surface-selected text-foreground" : "text-secondary hover:bg-surface-hover hover:text-foreground", busy && !loading && "opacity-60")}
              >
                <OrgAvatar name={o.name} className="size-[30px]" />
                <span className={cn("min-w-0 flex-1 truncate", active && "font-medium")}>{o.name}</span>
                {loading && <span role="status" aria-label="Switching" className="loader-ring size-4 shrink-0 rounded-full border border-border border-t-foreground" />}
                {active && !loading && <Check className="size-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />}
              </button>
            </li>
          );
        })}
        {visible.length === 0 && <li className="px-2 py-6 text-center text-sm text-muted-foreground">No organizations found</li>}
      </ul>

      <div className="shrink-0 border-t border-border-subtle px-3 py-2">
        <button
          type="button"
          disabled={busy}
          onClick={() => { router.push("/orgs/new"); onClose(); onSwitched?.(); }}
          className={cn("flex h-11 w-full items-center gap-3 rounded-[7px] px-3 text-sm text-secondary transition-colors hover:bg-surface-hover hover:text-foreground disabled:opacity-60", focus)}
        >
          <Plus className="size-[18px]" strokeWidth={1.75} aria-hidden="true" />
          New organization
        </button>
      </div>
    </div>
  );
}
