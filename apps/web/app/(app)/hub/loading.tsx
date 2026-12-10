import { PageHeader } from "@/components/layout/page";
import { SkeletonStage } from "@/components/ui/skeleton";
import { HubCardSkeleton } from "@/features/hub";

export default function Loading() {
  return (
    <>
      <PageHeader title="Registry" description="Skills, plugins and assets your organization publishes, scored for quality and ready to install." />
      <SkeletonStage>
        <div className="mt-[26px] flex flex-col gap-3 md:flex-row">
          <div className="h-11 flex-1 animate-pulse rounded-lg bg-surface" />
          <div className="h-11 w-full animate-pulse rounded-lg bg-surface md:w-[160px]" />
          <div className="h-11 w-full animate-pulse rounded-lg bg-surface md:w-[160px]" />
          <div className="h-11 w-full animate-pulse rounded-lg bg-surface md:w-[200px]" />
        </div>
        <div className="mt-4 flex gap-2">{Array.from({ length: 4 }).map((_, i) => <div key={i} className="h-[38px] w-20 animate-pulse rounded-[7px] bg-surface" />)}</div>
        <div className="mt-[22px] mb-3.5 h-4 w-32 animate-pulse rounded bg-surface" />
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => <HubCardSkeleton key={i} />)}
        </div>
      </SkeletonStage>
    </>
  );
}
