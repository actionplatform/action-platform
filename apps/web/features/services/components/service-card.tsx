import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/utils";
import { ServiceStatusBadge } from "./service-status-badge";
import type { ServiceDefinition } from "../model";

const FRAME = "flex h-full min-h-[140px] flex-col rounded-lg border border-border bg-surface p-4";

export function ServiceCard({ service, href }: { service: ServiceDefinition; href: string }) {
  const Icon = service.icon;
  const soon = service.availability === "coming-soon";

  const body = (
    <>
      <div className="flex items-start gap-3">
        <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-secondary" strokeWidth={1.75} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-medium">{service.name}</h3>
            {soon && <ServiceStatusBadge status="coming-soon" />}
          </div>
          <p className="mt-1 line-clamp-2 text-[13px] text-secondary">{service.description}</p>
        </div>
      </div>
      {!soon && (
        <span className="mt-auto flex items-center justify-end gap-1.5 pt-4 text-[13px] text-secondary group-hover:text-foreground">
          Configure
          <ArrowRight aria-hidden className="size-4" strokeWidth={1.75} />
        </span>
      )}
    </>
  );

  if (soon) return <div className={cn(FRAME, "opacity-80")}>{body}</div>;

  return (
    <Link
      href={href}
      className={cn(FRAME, "group transition-[background-color,border-color] duration-150 hover:border-border-hover hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground motion-reduce:transition-none")}
    >
      {body}
    </Link>
  );
}
