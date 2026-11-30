import { ArrowRight, Hourglass, ShieldCheck } from "lucide-react";
import Link from "next/link";
import type { ApprovalRow } from "@/lib/v1";
import { approvalHref, progressText, statusOf } from "./model";

type Props = { id: string; approval?: Pick<ApprovalRow, "status" | "approvals" | "required"> | null };

export function WaitingForApproval({ id, approval = null }: Props) {
  const pending = !approval || approval.status === "pending";
  const Icon = pending ? Hourglass : ShieldCheck;
  const title = pending ? "Waiting for approval" : `Approval ${statusOf(approval.status).label.toLowerCase()}`;
  const detail = pending
    ? `This deploy runs once its approvers approve it${approval ? ` (${progressText(approval)})` : ""}.`
    : approval.status === "approved" ? "The approvers approved it; the deploy goes on." : "Nothing runs: the deploy stopped.";

  return (
    <section aria-label="Approval" className="flex flex-wrap items-center gap-3 rounded-lg border border-status-run/30 bg-status-run/5 px-4 py-3 text-sm">
      <Icon aria-hidden className="size-4 shrink-0 text-status-run" strokeWidth={2} />
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{title}</span>
        <span className="block text-[13px] text-secondary">{detail}</span>
      </span>
      <Link href={approvalHref(id)} className="inline-flex min-h-9 items-center gap-1.5 rounded-md border border-border px-3 text-[13px] hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
        Open the request <ArrowRight aria-hidden className="size-3.5" strokeWidth={1.75} />
      </Link>
    </section>
  );
}
