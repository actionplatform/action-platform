import { ArrowRight, Hourglass } from "lucide-react";
import Link from "next/link";
import { approvalPath } from "@/lib/held";
import type { Held } from "@/lib/types";
import { cn } from "@/lib/utils";

export function HeldNotice({ held, className }: { held: Held; className?: string }) {
  return (
    <section role="status" aria-label="Waiting for approval" className={cn("flex flex-wrap items-center gap-3 rounded-lg border border-status-run/30 bg-status-run/5 px-4 py-3 text-sm", className)}>
      <Hourglass aria-hidden className="size-4 shrink-0 text-status-run" strokeWidth={2} />
      <span className="min-w-0 flex-1">
        <span className="block font-medium">Waiting for approval</span>
        <span className="block text-[13px] text-secondary">Nothing changed yet: the change runs once its approvers approve the request.</span>
      </span>
      <Link href={approvalPath(held.approval)} className="inline-flex min-h-9 items-center gap-1.5 rounded-md border border-border px-3 text-[13px] hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
        Open the request <ArrowRight aria-hidden className="size-3.5" strokeWidth={1.75} />
      </Link>
    </section>
  );
}
