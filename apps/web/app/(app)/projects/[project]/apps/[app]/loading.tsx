import { Block, SkeletonStage } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <SkeletonStage label="Loading app">
      <Block className="h-4 w-56" />
      <Block className="mt-4 h-[34px] w-72" />
      <Block className="mt-2 h-4 w-80" />
      <div className="mt-6 h-11 border-b border-border" />
      <div className="mt-6 mb-4 flex justify-end"><Block className="h-8 w-36" /></div>
      <div className="mt-5 grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: 4 }).map((_, i) => <Block key={i} className="h-[104px]" />)}</div>
      <div className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)]">
        <div className="space-y-4"><Block className="h-44" /><Block className="h-48" /><Block className="h-64" /><Block className="h-56" /></div>
        <div className="space-y-4"><Block className="h-64" /><Block className="h-24" /><Block className="h-28" /><Block className="h-40" /></div>
      </div>
    </SkeletonStage>
  );
}
