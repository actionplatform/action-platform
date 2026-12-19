import { Block } from "@/components/ui/skeleton";

export function ServiceHeaderSkeleton({ icon = false }: { icon?: boolean }) {
  return (
    <div aria-hidden>
      <Block className="h-4 w-72 max-w-full" />
      <div className="mt-3 flex items-start gap-3">
        {icon && <Block className="size-10 shrink-0" />}
        <div className="min-w-0 flex-1"><Block className="h-8 w-48" /><Block className="mt-2 h-5 w-80 max-w-full" /></div>
      </div>
    </div>
  );
}

export function ServiceSkeleton() {
  return (
    <div aria-busy aria-label="Loading services" role="status" className="space-y-6">
      <ServiceHeaderSkeleton />
      <div className="flex flex-col gap-3 sm:flex-row"><Block className="h-9 flex-1" /><Block className="h-9 sm:w-48" /></div>
      <div className="space-y-3">
        <Block className="h-5 w-24" />
        <Block className="h-[68px]" />
      </div>
      <div className="space-y-3">
        <Block className="h-5 w-40" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 3 }).map((_, i) => <Block key={i} className="h-[140px]" />)}</div>
      </div>
    </div>
  );
}

export function ServiceTabsSkeleton() {
  return (
    <div aria-hidden className="space-y-6">
      <ServiceHeaderSkeleton icon />
      <div className="flex h-11 items-end gap-3 border-b border-border">{Array.from({ length: 4 }).map((_, i) => <Block key={i} className="mb-2 h-4 w-24" />)}</div>
    </div>
  );
}
