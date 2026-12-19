"use client";

import type { LucideIcon } from "lucide-react";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import Link from "next/link";
import { type MouseEvent, type ReactNode, useEffect, useState } from "react";
import { Button } from "./button";
import { Hint } from "./hint";
import { Select } from "./select";
import { type Align, HIDE_BELOW, HIDE_COL_BELOW, type Hide, TABLE_CLASS, alignClass, widthOf } from "./table";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { cn } from "@/lib/utils";

export const PER_PAGE = [10, 25, 50, 100] as const;

export const TABLE = { toolbar: 56, header: 36, row: 44, footer: 56, rows: 10, padding: 16, gap: 16, radius: 10 } as const;

export type { Hide };
export type Column<T> = { key: string; label: string; width: number | string; align?: Align; numeric?: boolean; actions?: boolean; hideBelow?: Hide; render: (row: T, index: number) => ReactNode };

export type PageState = { total: number; page: number; per: number };

type Props<T> = {
  title: string;
  rows: T[];
  paging?: PageState;
  rowKey: (row: T) => string;
  columns: Column<T>[];
  noun: [string, string];
  meta?: ReactNode;
  action?: ReactNode;
  newHref?: string | null;
  newLabel?: string;
  empty: { icon: LucideIcon; title: string; text?: ReactNode; action?: ReactNode };
  pageKey?: string;
  rowClassName?: (row: T) => string | undefined;
  rowHref?: (row: T) => string;
  onRowSelect?: (row: T) => void;
  description?: ReactNode;
  headless?: boolean;
};

const INTERACTIVE = "a, button, input, select, textarea, [role='menu'], [role='menuitem']";

export function NewLink({ href, label }: { href: string; label: string }) {
  return <Link href={href} className="inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-md border border-border px-3 text-sm font-medium hover:border-border-hover hover:bg-surface-hover"><Plus className="size-3.5" strokeWidth={2} /> {label}</Link>;
}

function textOf(node: ReactNode): string | undefined {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) {
    const parts = node.map(textOf);
    return parts.every((p) => p !== undefined) ? parts.join("") : undefined;
  }
  return undefined;
}

export function Cell({ children, className, mono, muted, title }: { children: ReactNode; className?: string; mono?: boolean; muted?: boolean; title?: string }) {
  const [node, setNode] = useState<HTMLSpanElement | null>(null);
  const [cut, setCut] = useState(false);
  const [rendered, setRendered] = useState("");
  const full = title ?? textOf(children) ?? (rendered || undefined);

  useEffect(() => {
    if (!node) { setCut(false); return; }
    const check = () => { setCut(node.scrollWidth > node.clientWidth); setRendered(node.textContent ?? ""); };
    check();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(check);
    observer.observe(node);
    return () => observer.disconnect();
  }, [node, full]);

  const reachable = cut && !!full;
  const span = (
    <span
      ref={setNode}
      tabIndex={reachable ? 0 : undefined}
      suppressHydrationWarning
      className={cn("block min-w-0 truncate", mono && "font-mono text-[13px]", muted && "text-secondary", reachable && "rounded-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", className)}
    >
      {children}
    </span>
  );
  return reachable ? <Hint text={full} className="flex w-full min-w-0">{span}</Hint> : span;
}

export function Inline({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("flex min-w-0 items-center gap-2 whitespace-nowrap", className)}>{children}</span>;
}

export { widthOf };

export function columnClass<T>(c: Column<T>): string | undefined {
  return cn(alignClass(c.actions ? "right" : c.align, c.numeric), c.actions && "py-1", c.hideBelow && HIDE_BELOW[c.hideBelow]) || undefined;
}

function usePageNav(key = "") {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const pageKey = key ? `${key}_page` : "page";
  const perKey = key ? `${key}_per` : "per";
  return (next: { page?: number; per?: number }) => {
    const q = new URLSearchParams(params.toString());
    if (next.per !== undefined) { q.set(perKey, String(next.per)); q.set(pageKey, "1"); }
    if (next.page !== undefined) q.set(pageKey, String(next.page));
    router.replace(`${pathname}?${q.toString()}`, { scroll: false });
  };
}

export function PageFooter({ paging, noun, pageKey, shown, sizes = PER_PAGE }: { paging: PageState; noun: [string, string]; pageKey?: string; shown: number; sizes?: readonly number[] }) {
  const nav = usePageNav(pageKey);
  const pages = Math.max(1, Math.ceil(paging.total / Math.max(1, paging.per)));
  const from = paging.total === 0 ? 0 : (paging.page - 1) * paging.per + 1;
  const to = Math.min(paging.total, (paging.page - 1) * paging.per + shown);
  return (
    <footer className="sticky bottom-[calc(76px+env(safe-area-inset-bottom))] z-10 flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface px-4 py-2 text-[13px] text-secondary sm:flex-nowrap sm:gap-4 sm:py-0 md:bottom-0" style={{ minHeight: TABLE.footer }}>
      <span className="truncate">{from}–{to} of {paging.total} {paging.total === 1 ? noun[0] : noun[1]}</span>
      <div className="flex shrink-0 items-center gap-2">
        <Select size="sm" value={String(paging.per)} onChange={(v) => nav({ per: Number(v) })} aria-label="Items per page" options={sizes.map((n) => ({ value: String(n), label: `${n} per page` }))} className="w-32" />
        <Button size="icon" variant="ghost" aria-label="Previous page" disabled={paging.page <= 1} onClick={() => nav({ page: paging.page - 1 })}><ChevronLeft className="size-4" strokeWidth={1.75} /></Button>
        <span className="tabular-nums">{paging.page} / {pages}</span>
        <Button size="icon" variant="ghost" aria-label="Next page" disabled={paging.page >= pages} onClick={() => nav({ page: paging.page + 1 })}><ChevronRight className="size-4" strokeWidth={1.75} /></Button>
      </div>
    </footer>
  );
}

export function DataTable<T>({ title, rows, paging: paged, rowKey, columns, noun, meta, action, newHref, newLabel = "New", empty, pageKey, rowClassName, rowHref, onRowSelect, description, headless }: Props<T>) {
  const router = useRouter();
  const open = (row: T) => (e: MouseEvent) => {
    if ((e.target as HTMLElement).closest(INTERACTIVE)) return;
    if (rowHref) router.push(rowHref(row));
    else onRowSelect?.(row);
  };
  const paging = paged ?? { total: rows.length, page: 1, per: rows.length };
  const offset = (paging.page - 1) * paging.per;
  const slots = paged ? Math.max(0, paging.per - rows.length) : 0;
  const Icon = empty.icon;

  return (
    <section className="@container overflow-clip border border-border bg-surface" style={{ borderRadius: TABLE.radius }}>
      {!headless && (
        <header className="flex flex-col gap-2 border-b border-border px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:py-0" style={{ minHeight: TABLE.toolbar }}>
          <div className="min-w-0 sm:py-2">
            <div className="flex min-w-0 items-baseline gap-3">
              <h2 className="truncate text-sm font-semibold">{title}</h2>
              <span className="truncate text-[13px] text-secondary">{paging.total} {paging.total === 1 ? noun[0] : noun[1]}{meta && <span className="hidden sm:inline"> · {meta}</span>}</span>
            </div>
            {description && <p className="mt-0.5 truncate text-[13px] text-secondary">{description}</p>}
          </div>
          {(action || newHref) && (
            <div className="flex shrink-0 flex-wrap items-center gap-2 [&>*]:min-h-9 [&>*]:flex-1 sm:[&>*]:min-h-8 sm:[&>*]:flex-none">
              {action}
              {newHref && <NewLink href={newHref} label={newLabel} />}
            </div>
          )}
        </header>
      )}

      <ul className="divide-y divide-border-subtle @2xl:hidden">
        {paging.total === 0 && (
          <li className="px-4 py-10 text-center">
            <Icon className="mx-auto size-5 text-secondary" strokeWidth={1.5} />
            <div className="mt-3 text-sm font-medium">{empty.title}</div>
            {empty.text && <div className="mx-auto mt-0.5 max-w-md text-[13px] text-secondary">{empty.text}</div>}
            {empty.action && <div className="mt-4">{empty.action}</div>}
          </li>
        )}
        {rows.map((row, i) => {
          const [head, ...rest] = columns;
          const trailing = rest.filter((c) => c.actions);
          const fields = rest.filter((c) => !c.actions);
          return (
            <li key={rowKey(row)} onClick={open(row)} className={cn("px-4 py-3", (rowHref || onRowSelect) && "cursor-pointer hover:bg-surface-hover", rowClassName?.(row))}>
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1 text-sm">{head.render(row, offset + i)}</div>
                {trailing.length > 0 && <div className="flex shrink-0 items-center gap-1">{trailing.map((c) => <span key={c.key}>{c.render(row, offset + i)}</span>)}</div>}
              </div>
              {fields.length > 0 && (
                <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 text-[13px]">
                  {fields.map((c) => (
                    <div key={c.key} className="min-w-0">
                      <dt className="text-[11px] uppercase tracking-wide text-muted-foreground">{c.label}</dt>
                      <dd className="min-w-0 truncate">{c.render(row, offset + i)}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </li>
          );
        })}
      </ul>

      <div className="hidden @2xl:block">
        <table className="w-full table-fixed text-sm">
          <colgroup>{columns.map((c) => <col key={c.key} className={c.hideBelow ? HIDE_COL_BELOW[c.hideBelow] : undefined} style={{ width: widthOf(c.width) }} />)}</colgroup>
          <thead>
            <tr style={{ height: TABLE.header }}>
              {columns.map((c) => <th key={c.key} scope="col" className={cn(TABLE_CLASS.head, columnClass(c))}>{c.actions ? <span className="sr-only">{c.label || "Actions"}</span> : c.label}</th>)}
            </tr>
          </thead>
          <tbody className={TABLE_CLASS.body}>
            {paging.total === 0 && (
              <tr style={{ height: TABLE.row * TABLE.rows }}>
                <td colSpan={columns.length} className="px-4 text-center align-middle">
                  <Icon className="mx-auto size-5 text-secondary" strokeWidth={1.5} />
                  <div className="mt-3 text-sm font-medium">{empty.title}</div>
                  {empty.text && <div className="mx-auto mt-0.5 max-w-md text-[13px] text-secondary">{empty.text}</div>}
                  {empty.action && <div className="mt-4">{empty.action}</div>}
                </td>
              </tr>
            )}
            {rows.map((row, i) => (
              <tr key={rowKey(row)} onClick={open(row)} className={cn(TABLE_CLASS.row, (rowHref || onRowSelect) && "cursor-pointer", rowClassName?.(row))} style={{ height: TABLE.row }}>
                {columns.map((c) => <td key={c.key} className={cn(TABLE_CLASS.cell, columnClass(c))}>{c.render(row, offset + i)}</td>)}
              </tr>
            ))}
            {paging.total > 0 && Array.from({ length: slots }).map((_, i) => (
              <tr key={`slot-${i}`} aria-hidden style={{ height: TABLE.row }}><td colSpan={columns.length} /></tr>
            ))}
          </tbody>
        </table>
      </div>

      {paged && <PageFooter paging={paging} noun={noun} pageKey={pageKey} shown={rows.length} />}
    </section>
  );
}
