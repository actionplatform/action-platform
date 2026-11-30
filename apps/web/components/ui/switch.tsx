import { cn } from "@/lib/utils";

export function Switch({ on, label, disabled = false, busy = false, onClick }: { on: boolean; label: string; disabled?: boolean; busy?: boolean; onClick: () => void }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} aria-busy={busy || undefined} disabled={disabled} onClick={onClick} className={cn("relative h-6 w-10 shrink-0 rounded-full border transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground disabled:cursor-not-allowed disabled:opacity-50", on ? "border-foreground bg-primary" : "border-border-hover bg-surface-hover")}>
      <span aria-hidden className={cn("absolute top-[3px] size-4 rounded-full transition-all", on ? "left-[19px] bg-primary-foreground" : "left-[3px] bg-muted-foreground")} />
    </button>
  );
}
