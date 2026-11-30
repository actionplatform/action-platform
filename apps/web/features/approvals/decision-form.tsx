"use client";

import { Check, Info, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useId, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import type { ApprovalRow } from "@/lib/v1";
import { decideApproval } from "./actions";
import { decisionGate, outcomeText } from "./model";

type Props = { approval: Pick<ApprovalRow, "id" | "kind" | "status" | "can_decide" | "why_not" | "decisions" | "reason"> };

export function DecisionForm({ approval }: Props) {
  const router = useRouter();
  const noteId = useId();
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [choice, setChoice] = useState<"approve" | "reject" | null>(null);
  const [pending, start] = useTransition();
  const gate = decisionGate(approval);
  const outcome = outcomeText(approval);

  const decide = (decision: "approve" | "reject") => {
    setError(null);
    setChoice(decision);
    start(async () => {
      const r = await decideApproval(approval.id, decision, note);
      if (!r.ok) setError(r.error);
      else setNote("");
      router.refresh();
    });
  };

  if (!gate.show) {
    return (
      <div className="space-y-2 text-sm">
        {outcome && <p className="text-foreground">{outcome}</p>}
        {approval.status === "pending" && (
          <p className="flex gap-2 text-secondary">
            <Info aria-hidden className="mt-0.5 size-4 shrink-0" strokeWidth={1.75} />
            <span>{gate.reason}</span>
          </p>
        )}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="space-y-1.5">
        <label htmlFor={noteId} className="text-xs text-secondary">Note (optional)</label>
        <textarea id={noteId} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} rows={3} placeholder="Why you approve or reject; the requester sees it." className="block w-full resize-y px-3 py-2 text-sm" disabled={pending} />
      </div>
      {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button size="lg" onClick={() => decide("approve")} loading={pending && choice === "approve"} disabled={pending}>
          <Check className="size-4" strokeWidth={2} aria-hidden /> Approve
        </Button>
        <Button size="lg" variant="outline" className="text-status-bad" onClick={() => decide("reject")} loading={pending && choice === "reject"} disabled={pending}>
          <X className="size-4" strokeWidth={2} aria-hidden /> Reject
        </Button>
      </div>
    </div>
  );
}
