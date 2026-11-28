"use client";

import { KeyRound, LogOut } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { signOut } from "@/lib/auth-actions";
import { cn } from "@/lib/utils";

type User = { name: string; email: string };

const ghost = "flex size-10 items-center justify-center rounded-md text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";

function useSignOut() {
  const router = useRouter();
  return async () => { await signOut(); router.push("/login"); router.refresh(); };
}

export function UserMenu({ name, email }: User) {
  const out = useSignOut();
  return (
    <div className="flex items-center gap-3 border-t border-border px-5 py-4">
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-medium">{name}</div>
        <div className="truncate text-[13px] text-secondary">{email}</div>
      </div>
      <Link href="/organization/sessions" title="Connected apps" aria-label="Connected apps" className={ghost}>
        <KeyRound className="size-[18px]" strokeWidth={1.75} />
      </Link>
      <button type="button" title="Sign out" aria-label="Sign out" className={ghost} onClick={out}>
        <LogOut className="size-[18px]" strokeWidth={1.75} />
      </button>
    </div>
  );
}

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
}

export function RailUserMenu({ name, email, versions, expanded = false }: User & { versions: { web: string; api: string; lib: string }; expanded?: boolean }) {
  const out = useSignOut();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", key);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-label={`Account: ${name}`}
        title={expanded ? undefined : name}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={expanded ? "flex h-11 w-full items-center gap-3 rounded-[10px] px-1.5 text-left transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground" : "flex size-9 items-center justify-center rounded-full bg-surface-selected text-xs font-semibold text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground"}
      >
        {expanded ? (
          <>
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-selected text-xs font-semibold text-foreground">{initials(name)}</span>
            <span className="min-w-0 flex-1 truncate text-sm font-medium">{name}</span>
          </>
        ) : initials(name)}
      </button>
      {open && (
        <div className={cn("absolute z-20 rounded-md border border-border bg-surface p-1", expanded ? "bottom-full left-0 mb-2 w-full min-w-56" : "bottom-0 left-full ml-2 w-64")}>
          <div className="px-2.5 py-2">
            <div className="truncate text-sm font-medium">{name}</div>
            <div className="truncate text-[13px] text-secondary">{email}</div>
          </div>
          <div className="my-1 h-px bg-border" />
          <Link href="/organization/sessions" className="flex h-9 items-center gap-2 rounded px-2.5 text-sm text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
            <KeyRound className="size-4" strokeWidth={1.75} /> Connected apps
          </Link>
          <button type="button" onClick={out} className="flex h-9 w-full items-center gap-2 rounded px-2.5 text-left text-sm text-secondary hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
            <LogOut className="size-4" strokeWidth={1.75} /> Sign out
          </button>
          <div className="my-1 h-px bg-border" />
          <div className="flex flex-wrap gap-x-3 px-2.5 py-2 font-mono text-[11px] text-muted-foreground">
            <span>web {versions.web}</span>
            <span>api {versions.api}</span>
            <span>lib {versions.lib}</span>
          </div>
        </div>
      )}
    </div>
  );
}
