import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { ApiError } from "@/lib/api";
import type { HubItemDetail } from "@/lib/api/hub";
import { isAdmin } from "@/lib/permissions";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { HubErrorState, HubItemView, PublishVersionButton } from "@/features/hub";

export const dynamic = "force-dynamic";

export default async function HubItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { session } = await requireOrg();

  let item: HubItemDetail | null = null;

  try {
    item = await v1.hubItem(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
  }

  if (!item) {
    return (
      <>
        <PageHeader title="Registry" />
        <HubErrorState />
      </>
    );
  }

  return (
    <>
      <Link href="/hub" className="mb-3 inline-flex items-center gap-1 text-[13px] text-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
        <ChevronLeft aria-hidden className="size-4" strokeWidth={1.75} />Registry
      </Link>
      <HubItemView item={item} canYank={isAdmin(session.role)} actions={<PublishVersionButton item={{ id: item.id, name: item.name }} />} />
    </>
  );
}
