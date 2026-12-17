import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function PageHeader({ title, badge, description, shortDescription, actions }: { title: string; badge?: ReactNode; description?: string; shortDescription?: string; actions?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-col gap-4 md:mb-6 md:flex-row md:items-start md:justify-between">
      <div className="min-w-0">
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="min-w-0 break-words text-[26px] font-semibold leading-8">{title}</h1>
          {badge}
        </div>
        {shortDescription && <p className="mt-1 line-clamp-2 text-sm text-secondary md:hidden">{shortDescription}</p>}
        {description && <p className={cn("mt-1.5 text-[15px] text-secondary", shortDescription && "hidden md:block")}>{description}</p>}
      </div>
      {actions && <div className="flex min-w-0 flex-wrap gap-2 md:shrink-0 md:flex-nowrap [&>a]:min-w-[8rem] [&>a]:flex-1 [&>button]:min-w-[8rem] [&>button]:flex-1 md:[&>a]:flex-none md:[&>button]:flex-none [&>a>button]:h-12 [&>a>button]:w-full [&>a>button]:whitespace-nowrap [&>button]:h-12 [&>button]:w-full [&>button]:whitespace-nowrap md:[&>a>button]:h-9 md:[&>a>button]:w-auto md:[&>button]:h-9 md:[&>button]:w-auto">{actions}</div>}
    </div>
  );
}
