import { cn } from "@/lib/utils";
import { initials } from "./org-filter";

export function OrgAvatar({ name, className }: { name: string; className?: string }) {
  return (
    <span aria-hidden="true" className={cn("flex shrink-0 items-center justify-center rounded-md border border-border bg-background text-[11px] font-semibold text-secondary", className)}>
      {initials(name)}
    </span>
  );
}
