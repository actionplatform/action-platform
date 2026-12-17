import { PageSkeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return <PageSkeleton title="Approvals" description="Requests on your teams' projects: the ones you may decide and the ones you made." variant="table" label="Loading approvals" />;
}
