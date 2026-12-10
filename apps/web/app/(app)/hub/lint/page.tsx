import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { LintGuide } from "@/features/hub";
import { requireOrg } from "@/lib/session";

export default async function HubLintPage() {
  await requireOrg();

  return (
    <div className="space-y-4">
      <Link href="/hub" className="inline-flex items-center gap-1.5 text-[13px] text-secondary hover:text-foreground"><ArrowLeft className="size-3.5" strokeWidth={1.75} /> Registry</Link>
      <LintGuide />
    </div>
  );
}
