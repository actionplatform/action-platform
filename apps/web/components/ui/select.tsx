"use client";

import { Check, ChevronDown, Search } from "lucide-react";
import { type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";
import { Input } from "./input";

export type SelectOption = { value: string; label: string; hint?: string; disabled?: boolean; icon?: ReactNode };

type Props = {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  mono?: boolean;
  size?: "sm" | "md" | "lg";
  icon?: ReactNode;
  className?: string;
  autoFocus?: boolean;
  searchable?: boolean;
  searchLabel?: string;
  "aria-label"?: string;
};

const HEIGHTS = { sm: "h-8 text-[13px]", md: "h-9 text-[13px]", lg: "h-10 text-sm" };
const SEARCH_HEIGHT = 45;

export function filterOptions(options: SelectOption[], query: string): SelectOption[] {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return options;
  return options.filter((o) => words.every((w) => o.label.toLowerCase().includes(w)));
}

export function Select({ value, options, onChange, placeholder = "Select…", disabled, mono, size = "md", icon, className, autoFocus, searchable, searchLabel = "Search", "aria-label": ariaLabel }: Props) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [query, setQuery] = useState("");
  const [rect, setRect] = useState<{ top: number; bottom: number; left: number; width: number; up: boolean } | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const id = useId();
  const selected = options.find((o) => o.value === value) ?? null;
  const shown = searchable ? filterOptions(options, query) : options;

  const place = () => {
    const b = button.current?.getBoundingClientRect();
    if (!b) return;
    const height = Math.min(320, options.length * 36 + 8) + (searchable ? SEARCH_HEIGHT : 0);
    const up = b.bottom + height + 8 > window.innerHeight && b.top > height + 8;
    const width = Math.max(b.width, searchable ? 240 : 0);
    const left = Math.max(8, Math.min(b.left, window.innerWidth - width - 8));
    setRect({ top: b.bottom + 4, bottom: window.innerHeight - b.top + 4, left, width, up });
  };

  const latest = useRef({ place, options, value });

  useLayoutEffect(() => {
    latest.current = { place, options, value };
  });

  useLayoutEffect(() => {
    if (!open) return;
    const { place, options, value } = latest.current;
    place();
    setQuery("");
    setActive(Math.max(0, options.findIndex((o) => o.value === value)));
    const onScroll = () => latest.current.place();
    window.addEventListener("resize", onScroll);
    window.addEventListener("scroll", onScroll, true);
    return () => { window.removeEventListener("resize", onScroll); window.removeEventListener("scroll", onScroll, true); };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!button.current?.contains(e.target as Node) && !popup.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    popup.current?.querySelector<HTMLElement>(`[data-index="${active}"]`)?.scrollIntoView?.({ block: "nearest" });
  }, [open, active]);

  const close = () => { setOpen(false); button.current?.focus(); };

  const pick = (o: SelectOption) => { if (o.disabled) return; onChange(o.value); close(); };

  const move = (delta: number) => {
    if (!shown.length) return;
    let i = active;
    for (let n = 0; n < shown.length; n++) {
      i = (i + delta + shown.length) % shown.length;
      if (!shown[i].disabled) break;
    }
    setActive(i);
  };

  const onKey = (e: React.KeyboardEvent, typing: boolean) => {
    if (disabled) return;
    if (!open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); setOpen(true); }
      return;
    }
    if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Home" && !typing) { e.preventDefault(); setActive(0); }
    else if (e.key === "End" && !typing) { e.preventDefault(); setActive(shown.length - 1); }
    else if (e.key === "Enter" || (e.key === " " && !typing)) { e.preventDefault(); if (shown[active]) pick(shown[active]); }
    else if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Tab") { if (typing) button.current?.focus(); setOpen(false); }
  };

  const list = (
    <ul
      id={id}
      role="listbox"
      aria-label={ariaLabel}
      aria-activedescendant={shown[active] ? `${id}-${active}` : undefined}
      className="max-h-80 overflow-auto p-1"
    >
      {shown.length === 0 && <li className="px-2.5 py-2 text-[13px] text-muted-foreground">{searchable && query ? "No match" : "No options"}</li>}
      {shown.map((o, i) => (
        <li
          key={o.value}
          id={`${id}-${i}`}
          data-index={i}
          role="option"
          aria-selected={o.value === value}
          aria-disabled={o.disabled}
          onMouseEnter={() => !o.disabled && setActive(i)}
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => pick(o)}
          className={cn(
            "flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-[13px]",
            i === active && !o.disabled ? "bg-surface-hover text-foreground ring-1 ring-inset ring-border-hover" : "text-secondary",
            o.disabled && "cursor-not-allowed opacity-50",
            mono && "font-mono",
          )}
        >
          {o.icon && <span aria-hidden className="flex shrink-0 items-center">{o.icon}</span>}
          <span className="min-w-0 flex-1 truncate">{o.label}{o.hint && <span className="ml-2 font-sans text-xs text-muted-foreground">{o.hint}</span>}</span>
          {o.value === value && <Check className="size-3.5 shrink-0" strokeWidth={2.5} />}
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <button
        ref={button}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        aria-label={ariaLabel}
        disabled={disabled}
        autoFocus={autoFocus}
        onClick={() => !disabled && setOpen((v) => !v)}
        onKeyDown={(e) => onKey(e, false)}
        className={cn(
          "flex w-full items-center gap-2 rounded-md border border-border bg-background pl-3 pr-2.5 text-left text-foreground transition-colors",
          "hover:border-border-hover focus-visible:outline-none focus-visible:border-foreground focus-visible:ring-1 focus-visible:ring-foreground",
          "disabled:cursor-not-allowed disabled:opacity-50",
          open && "border-foreground",
          HEIGHTS[size],
          className,
        )}
      >
        {icon && <span className="shrink-0 text-secondary">{icon}</span>}
        {selected?.icon && <span aria-hidden className="flex shrink-0 items-center">{selected.icon}</span>}
        <span className={cn("min-w-0 flex-1 truncate", mono && "font-mono", !selected && "text-muted-foreground")}>{selected ? selected.label : placeholder}</span>
        <ChevronDown className={cn("size-4 shrink-0 text-secondary transition-transform duration-150", open && "rotate-180")} strokeWidth={1.75} />
      </button>
      {open && rect && createPortal(
        <div
          ref={popup}
          style={rect.up ? { bottom: rect.bottom, left: rect.left, width: rect.width } : { top: rect.top, left: rect.left, width: rect.width }}
          className={cn("fixed z-50 overflow-hidden rounded-lg border border-border bg-surface shadow-[0_12px_32px_rgba(0,0,0,0.55)]", rect.up ? "origin-bottom" : "origin-top", "select-in")}
        >
          {searchable && (
            <div className="relative border-b border-border p-1.5">
              <Search aria-hidden className="pointer-events-none absolute left-4 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" strokeWidth={2} />
              <Input
                autoFocus
                type="text"
                role="combobox"
                aria-label={searchLabel}
                aria-autocomplete="list"
                aria-expanded
                aria-controls={id}
                aria-activedescendant={shown[active] ? `${id}-${active}` : undefined}
                value={query}
                onChange={(e) => { setQuery(e.target.value); setActive(0); }}
                onKeyDown={(e) => onKey(e, true)}
                placeholder={searchLabel}
                className="h-8 pl-8 text-[13px]"
              />
            </div>
          )}
          {list}
        </div>,
        document.body,
      )}
    </>
  );
}
