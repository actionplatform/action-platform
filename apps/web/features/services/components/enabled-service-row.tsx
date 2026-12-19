import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ServiceStatusBadge } from "./service-status-badge";
import type { ServiceDefinition } from "../model";

export function EnabledServiceRow({ service, href, summary }: { service: ServiceDefinition; href: string; summary?: string }) {
  const Icon = service.icon;

  return (
    <Link
      href={href}
      className="group flex items-center gap-3 rounded-lg border border-border bg-surface px-4 py-3 transition-[background-color,border-color] duration-150 hover:border-border-hover hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground motion-reduce:transition-none"
    >
      <Icon aria-hidden className="size-5 shrink-0 text-secondary" strokeWidth={1.75} />
      <div className="grid min-w-0 flex-1 items-center gap-x-4 gap-y-0.5 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
        <span className="flex min-w-0 items-center gap-2">
          <span className="truncate text-sm font-medium">{service.name}</span>
          <ServiceStatusBadge status="enabled" />
        </span>
        {summary && <span className="truncate text-[13px] text-secondary">{summary}</span>}
      </div>
      <span className="inline-flex shrink-0 items-center gap-1.5 text-[13px] text-secondary group-hover:text-foreground">
        Manage
        <ArrowRight aria-hidden className="size-4" strokeWidth={1.75} />
      </span>
    </Link>
  );
}
