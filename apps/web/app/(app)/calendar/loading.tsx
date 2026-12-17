import { PageSkeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return <PageSkeleton title="Calendar" description="Production deploys that happened and the freeze windows that hold them." variant="panels" label="Loading calendar" />;
}
