import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { PublishForm } from "@/features/hub";
import { ApiError } from "@/lib/api";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";

export const dynamic = "force-dynamic";

export default async function HubPublishVersionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  await requireOrg();

  let name: string;

  try {
    name = (await v1.hubItem(id)).name;
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();

    throw e;
  }

  return (
    <div className="space-y-4">
      <Link href={`/hub/${id}`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> {name}</Link>
      <PublishForm item={{ id, name }} />
    </div>
  );
}
