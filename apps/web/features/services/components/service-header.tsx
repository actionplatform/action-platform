import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import { Fragment, type ReactNode } from "react";
import { cn } from "@/lib/utils";

export type Crumb = { label: string; href?: string };

export function ServiceBreadcrumb({ crumbs }: { crumbs: Crumb[] }) {
  return (
    <nav aria-label="Breadcrumb" className="min-w-0 text-[13px] text-muted-foreground">
      <ol className="flex min-w-0 items-center gap-1.5">
        {crumbs.map((crumb, i) => {
          const last = i === crumbs.length - 1;
          const folded = i < crumbs.length - 2;

          return (
            <Fragment key={`${i}-${crumb.label}`}>
              <li className={cn("min-w-0", last ? "truncate" : "shrink-0", folded && "hidden sm:block")}>
                {crumb.href && !last ? (
                  <Link href={crumb.href} className="rounded-sm hover:text-foreground focus-visible:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">{crumb.label}</Link>
                ) : (
                  <span aria-current={last ? "page" : undefined} className={cn("block truncate", last && "text-secondary")}>{crumb.label}</span>
                )}
              </li>
              {!last && <li aria-hidden className={cn("shrink-0", folded && "hidden sm:block")}>/</li>}
            </Fragment>
          );
        })}
      </ol>
    </nav>
  );
}

export function ServiceHeader({ crumbs, icon: Icon, title, badge, description, actions }: { crumbs: Crumb[]; icon?: LucideIcon; title: string; badge?: ReactNode; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header>
      <ServiceBreadcrumb crumbs={crumbs} />
      <div className="mt-3 flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          {Icon && (
            <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-lg border border-border bg-surface text-secondary">
              <Icon className="size-5" strokeWidth={1.75} />
            </span>
          )}
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h1 className="text-[26px] font-semibold leading-8">{title}</h1>
              {badge}
            </div>
            {description && <p className="mt-1 text-[15px] text-secondary">{description}</p>}
          </div>
        </div>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  );
}
