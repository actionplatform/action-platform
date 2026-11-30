"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { leaveOrganization } from "./actions";

export function LeaveOrganizationCard({ name, lastOwner }: { name: string; lastOwner: boolean }) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const leave = () =>
    start(async () => {
      setError(null);
      const r = await leaveOrganization();
      if (!r.ok) { setError(r.error); return; }
      router.push(r.data.next ? "/projects" : "/orgs/new");
      router.refresh();
    });

  return (
    <Panel>
      <PanelHeader
        title="Leave organization"
        description={lastOwner ? `You are the last owner of ${name}: make someone else an owner before you leave.` : `Takes you out of ${name} and its teams. Your account stays; an owner or admin can invite you back.`}
        aside={!asking && <Button variant="outline" size="sm" disabled={lastOwner || pending} onClick={() => setAsking(true)}><LogOut className="size-3.5" strokeWidth={1.75} aria-hidden="true" /> Leave organization</Button>}
      />
      {asking && (
        <PanelBody className="space-y-3 text-sm">
          <p>You lose every project and team in {name}, and your tokens stop reaching it at once.</p>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="destructive" size="sm" disabled={pending} onClick={leave}>{pending ? "Leaving…" : `Leave ${name}`}</Button>
            <Button variant="ghost" size="sm" disabled={pending} onClick={() => { setAsking(false); setError(null); }}>Cancel</Button>
          </div>
          {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
        </PanelBody>
      )}
    </Panel>
  );
}
