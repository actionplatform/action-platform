"use client";

import { type KeyboardEvent, useRef } from "react";
import { cn } from "@/lib/utils";

export type Segment<T extends string> = { id: T; label: string; hint?: string; disabled?: boolean; title?: string };

const STEPS: Record<string, 1 | -1> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

export function SegmentedControl<T extends string>({ value, options, onChange, label, className }: { value: T; options: Segment<T>[]; onChange: (v: T) => void; label: string; className?: string }) {
  const group = useRef<HTMLDivElement>(null);

  const move = (event: KeyboardEvent<HTMLDivElement>) => {
    const step = STEPS[event.key];
    if (!step) return;

    const enabled = options.filter((o) => !o.disabled);
    if (enabled.length === 0) return;

    const at = enabled.findIndex((o) => o.id === value);
    const next = enabled[(at + step + enabled.length) % enabled.length];

    event.preventDefault();
    onChange(next.id);
    group.current?.querySelectorAll<HTMLButtonElement>("button")[options.indexOf(next)]?.focus();
  };

  const anchor = (options.find((o) => o.id === value && !o.disabled) ?? options.find((o) => !o.disabled))?.id;

  return (
    <div ref={group} role="radiogroup" aria-label={label} onKeyDown={move} className={cn("grid h-[42px] w-full overflow-hidden rounded-[7px] border border-border", className)} style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
      {options.map((o) => (
        <button key={o.id} type="button" role="radio" aria-checked={value === o.id} tabIndex={anchor === o.id ? 0 : -1} disabled={o.disabled} title={o.title} onClick={() => onChange(o.id)} className={cn("flex flex-col items-center justify-center px-3 text-sm leading-tight transition-colors focus-visible:outline-none focus-visible:bg-surface-hover focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-foreground disabled:cursor-not-allowed disabled:opacity-50", value === o.id ? "bg-surface-selected text-foreground" : "text-secondary enabled:hover:text-foreground")}>
          <span>{o.label}</span>
          {o.hint && <span className={cn("font-mono text-[11px]", value === o.id ? "text-secondary" : "text-muted-foreground")}>{o.hint}</span>}
        </button>
      ))}
    </div>
  );
}
