import { Block } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div aria-busy className="flex h-[calc(100dvh-15rem)] min-h-[560px] flex-col">
      <div className="mb-4 border-t border-border-subtle pt-4">
        <Block className="h-7 w-28" />
      </div>
      <div className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-hidden rounded-lg border border-border bg-surface md:grid-cols-[clamp(300px,32%,420px)_minmax(0,1fr)]">
        <div className="flex flex-col gap-2 border-border p-3 md:border-r">
          <Block className="h-9" />
          <Block className="h-9" />
          {Array.from({ length: 5 }).map((_, i) => <Block key={i} className="h-[72px] bg-surface-hover" />)}
        </div>
        <div className="hidden flex-col gap-3 p-5 md:flex">
          <Block className="h-6 w-2/3" />
          <Block className="h-4 w-1/2" />
          <Block className="h-4 w-1/3" />
          {Array.from({ length: 4 }).map((_, i) => <Block key={i} className="h-12 bg-surface-hover" />)}
        </div>
      </div>
    </div>
  );
}
