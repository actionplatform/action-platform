"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { ListFooter } from "@/components/ui/list-footer";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { ContextEntry, ContextProposals } from "@/lib/api/context";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { EntryEditor } from "./entry-editor";
import { Markdown } from "./markdown";
import { discardProposal } from "./actions";

export function ProposalsPanel({ projectId, appId, proposals }: { projectId: string; appId: string; proposals: ContextProposals }) {
  const router = useRouter();
  const page = usePaged(proposals.items, "proposals");
  const [reviewing, setReviewing] = useState<ContextEntry | null>(null);
  const [discarding, setDiscarding] = useState<ContextEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  if (proposals.items.length === 0) return null;

  const discard = () => start(async () => {
    if (!discarding) return;

    const r = await discardProposal(projectId, appId, discarding.id);

    if (!r.ok) {
      setError(r.error);
      return;
    }

    setDiscarding(null);
    router.refresh();
  });

  return (
    <section aria-label="Proposed entries" className="mb-4 flex flex-col gap-3">
      {page.items.map((e) => (
        <Panel key={e.id}>
          <PanelHeader
            title={e.title}
            description={`Proposed by an agent session ${relativeTime(e.created_at)}; not in the context until saved`}
            aside={proposals.can_write ? (
              <div className="flex gap-2">
                <Button size="sm" onClick={() => setReviewing(e)} aria-label={`Review ${e.title}`}>Review</Button>
                <Button size="sm" variant="outline" onClick={() => { setError(null); setDiscarding(e); }} aria-label={`Discard ${e.title}`}>Discard</Button>
              </div>
            ) : undefined}
          />
          <PanelBody className="flex flex-col gap-3">
            <div><Badge>proposed</Badge></div>
            <Markdown source={e.body} />
          </PanelBody>
        </Panel>
      ))}
      <ListFooter framed paging={page} shown={page.items.length} noun={["proposal", "proposals"]} pageKey="proposals" />
      {reviewing && (
        <EntryEditor
          key={reviewing.id}
          projectId={projectId}
          appId={appId}
          entry={reviewing}
          onClose={() => setReviewing(null)}
          onSaved={() => { setReviewing(null); router.refresh(); }}
        />
      )}
      <ConfirmDialog
        open={discarding !== null}
        onClose={() => { if (!pending) setDiscarding(null); }}
        title={discarding ? `Discard ${discarding.title}?` : ""}
        description="The proposed entry never reaches the context."
        confirmLabel="Discard"
        danger
        pending={pending}
        onConfirm={discard}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </ConfirmDialog>
    </section>
  );
}
