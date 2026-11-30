import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ApiError } from "@/lib/api";
import { requireOrg } from "@/lib/session";
import { v1 } from "@/lib/v1";
import { ApprovalDetail } from "@/features/approvals";

export const dynamic = "force-dynamic";

export default async function ApprovalPage({ params }: { params: Promise<{ id: string }> }) {
  await requireOrg();
  const { id } = await params;
  const approval = await v1.approval(decodeURIComponent(id)).catch((e) => {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  });

  return (
    <div className="space-y-4">
      <Link href={`/approvals${approval.status === "pending" ? "" : "?tab=history"}`} className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft aria-hidden className="size-3.5" strokeWidth={1.75} /> Approvals</Link>
      <ApprovalDetail approval={approval} />
    </div>
  );
}
