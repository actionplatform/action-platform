"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageFooter } from "@/components/ui/data-table";
import { Dialog } from "@/components/ui/dialog";
import type { HubVersionRow } from "@/lib/api/hub";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { yankVersion } from "./actions";
import { formatSize, versionLabel } from "./hub-item";
import { ScoreBadge } from "./score-badge";

export function VersionsList({ itemId, versions, canYank }: { itemId: string; versions: HubVersionRow[]; canYank: boolean }) {
  const router = useRouter();
  const [target, setTarget] = useState<HubVersionRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const page = usePaged(versions, "versions");

  const close = () => {
    if (pending) return;

    setTarget(null);
    setError(null);
  };

  const confirm = () => {
    if (!target) return;

    start(async () => {
      const r = await yankVersion(itemId, target.version);

      if (!r.ok) {
        setError(r.error);

        return;
      }

      setTarget(null);
      setError(null);
      router.refresh();
    });
  };

  return (
    <section aria-labelledby="hub-versions" className="overflow-hidden rounded-lg border border-border bg-surface">
      <div className="border-b border-border px-4 py-3"><h2 id="hub-versions" className="text-sm font-semibold">Versions</h2></div>

      {versions.length === 0 ? (
        <p className="px-4 py-6 text-sm text-secondary">No versions yet.</p>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {page.items.map((v) => (
            <li key={v.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-medium">{versionLabel(v.version)}</span>
                  {v.yanked_at && <Badge tone="danger" className="h-5 px-2">Yanked</Badge>}
                  {v.targets.map((t) => <Badge key={t} className="h-5 px-2 font-mono">{t}</Badge>)}
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{relativeTime(v.created_at)} · {formatSize(v.size)}</p>
                {v.changelog && <p className="mt-1 line-clamp-2 text-[13px] text-secondary">{v.changelog}</p>}
              </div>
              <ScoreBadge score={v.quality_score} />
              {canYank && !v.yanked_at && <Button size="sm" variant="outline" aria-label={`Yank ${v.version}`} onClick={() => setTarget(v)}>Yank</Button>}
            </li>
          ))}
        </ul>
      )}

      {versions.length > 0 && <PageFooter paging={page} noun={["version", "versions"]} pageKey="versions" shown={page.items.length} />}

      <Dialog
        open={target !== null}
        onClose={close}
        title={`Yank ${target ? versionLabel(target.version) : ""}`}
        description="A yanked version stays downloadable but is no longer installed."
        footer={<><Button variant="ghost" onClick={close} disabled={pending}>Cancel</Button><Button variant="danger" onClick={confirm} loading={pending}>Yank version</Button></>}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </Dialog>
    </section>
  );
}
