export function HubCardSkeleton() {
  return (
    <div aria-hidden className="flex min-h-[196px] flex-col rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        <div className="size-[42px] animate-pulse rounded-lg bg-surface-hover" />
        <div className="flex-1 space-y-2 pt-1">
          <div className="h-4 w-1/3 animate-pulse rounded bg-surface-hover" />
          <div className="h-3 w-1/2 animate-pulse rounded bg-surface-hover" />
        </div>
        <div className="h-6 w-20 animate-pulse rounded-full bg-surface-hover" />
      </div>
      <div className="mt-3 space-y-2">
        <div className="h-3 w-full animate-pulse rounded bg-surface-hover" />
        <div className="h-3 w-3/4 animate-pulse rounded bg-surface-hover" />
      </div>
      <div className="mt-auto border-t border-border-subtle pt-3.5"><div className="h-3 w-1/2 animate-pulse rounded bg-surface-hover" /></div>
    </div>
  );
}
