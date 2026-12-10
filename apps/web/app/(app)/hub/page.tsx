import { PageHeader } from "@/components/layout/page";
import { HubActions, HubCatalog, HubErrorState } from "@/features/hub";
import type { HubItemRow } from "@/lib/api/hub";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export const dynamic = "force-dynamic";

export default async function HubPage() {
  await requireOrg();

  let items: HubItemRow[] | null = null;

  try {
    items = await v1.hubItems();
  } catch {}

  if (!items) {
    return (
      <>
        <PageHeader title="Registry" description="Skills, plugins and assets your organization publishes, scored for quality and ready to install." />
        <HubErrorState />
      </>
    );
  }

  return <HubCatalog items={items} actions={<HubActions />} />;
}
