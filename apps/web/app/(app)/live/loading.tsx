import { PageHeader } from "@/components/layout/page";
import { PanelSkeleton, SkeletonStage } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <>
      <PageHeader title="Live" description="Tasks and routines running on your team's machines." />
      <SkeletonStage>
        <div className="flex flex-wrap items-start gap-5">
          <div className="min-w-0 flex-[1_1_380px]"><PanelSkeleton rows={5} /></div>
          <div className="min-w-0 flex-[1.2_1_380px]"><PanelSkeleton rows={4} /></div>
        </div>
      </SkeletonStage>
    </>
  );
}
