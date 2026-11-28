"use client";

import { type ReactNode, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";

const GAP = 10;

export function Tooltip({ label, shortcut, children, className }: { label: string; shortcut?: string; children: ReactNode; className?: string }) {
  const id = useId();
  const anchor = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [box, setBox] = useState<{ top: number; left: number } | null>(null);

  useLayoutEffect(() => {
    if (!open || !anchor.current) { setBox(null); return; }
    const r = anchor.current.getBoundingClientRect();
    setBox({ top: r.top + r.height / 2, left: r.right + GAP });
  }, [open]);

  return (
    <span
      ref={anchor}
      className={cn("inline-flex", className)}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
      onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}
    >
      {children}
      {open && box && typeof document !== "undefined" && createPortal(
        <span
          id={id}
          role="tooltip"
          style={{ position: "fixed", top: box.top, left: box.left, transform: "translateY(-50%)" }}
          className="pointer-events-none z-50 flex items-center gap-2 whitespace-nowrap rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs text-foreground"
        >
          {label}
          {shortcut && <kbd className="rounded border border-border px-1 font-mono text-[11px] text-secondary">{shortcut}</kbd>}
        </span>,
        document.body,
      )}
    </span>
  );
}
