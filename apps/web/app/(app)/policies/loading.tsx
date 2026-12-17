import { PageSkeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return <PageSkeleton title="Policies" description="For each action: whether it waits for an approval, which roles approve it, and how many approvals it needs." variant="panels" label="Loading policies" />;
}
