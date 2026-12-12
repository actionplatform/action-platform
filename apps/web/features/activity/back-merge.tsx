"use client";

import { ExternalLink, GitMerge, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import type { BackMergeRow, SyncDevelopRow } from "@/lib/v1";
import { previewSyncDevelop, syncDevelop } from "./actions";

const SHOWN = 10;

export function backMergeLine(row: BackMergeRow): string | null {
  const pr = row.pr_number ? ` · PR #${row.pr_number}` : "";
  if (row.status === "pending") return `back-merge pending: ${row.reason ?? "waiting for someone"}${pr}`;
  if (row.status === "waiting") return `back-merge waiting on CI${pr}`;
  return null;
}

export function BackMergeBanner({ row }: { row: BackMergeRow | null }) {
  const line = row ? backMergeLine(row) : null;
  if (!row || !line) return null;
  return (
    <div role="status" className="flex flex-col gap-3 rounded-lg border border-border bg-surface px-4 py-3 sm:flex-row sm:items-center">
      <GitMerge className="size-5 shrink-0 text-secondary" strokeWidth={1.75} />
      <div className="min-w-0 flex-1 text-sm">
        <div className="font-medium break-words">{line}</div>
        <div className="text-[13px] text-secondary">
          <span className="font-mono">{row.branch}</span> brings <span className="font-mono">{row.stable}</span> back into <span className="font-mono">develop</span>; a release from <span className="font-mono">develop</span> is refused until it is merged.
        </div>
      </div>
      {row.pr_url && (
        <a href={row.pr_url} target="_blank" rel="noreferrer" className="shrink-0">
          <Button variant="outline">Open PR #{row.pr_number} <ExternalLink className="size-3.5" strokeWidth={1.75} /></Button>
        </a>
      )}
    </div>
  );
}

export function SyncDevelopButton({ projectId, appId }: { projectId: string; appId: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<SyncDevelopRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [syncing, startSync] = useTransition();

  useEffect(() => {
    if (!open) return;

    let current = true;
    setPreview(null);
    setError(null);

    previewSyncDevelop(projectId, appId).then((r) => {
      if (!current) return;

      if (r.ok) setPreview(r.data);
      else setError(r.error);
    });

    return () => {
      current = false;
    };
  }, [open, projectId, appId]);

  const confirm = () => {
    startSync(async () => {
      const r = await syncDevelop(projectId, appId);
      if (!r.ok) { setError(r.error); return; }
      setOpen(false);
      setNotice(`Queued: the platform opens ${r.data.branch ?? "the sync branch"} into develop.`);
      router.refresh();
    });
  };

  const behind = preview?.behind ?? [];
  const blocked = !preview || !!preview.open || behind.length === 0 || !preview.develop;

  return (
    <div className="space-y-1">
      <Button variant="outline" onClick={() => { setNotice(null); setOpen(true); }}><GitMerge className="size-3.5" strokeWidth={1.75} /> Sync develop</Button>
      {notice && <p role="status" className="text-[13px] text-foreground">{notice}</p>}
      <ConfirmDialog
        open={open}
        onClose={() => setOpen(false)}
        onConfirm={confirm}
        title="Sync develop"
        description="Opens a pull request from a chore/sync branch cut from the stable branch into develop. In auto mode the platform merges it once CI, reviews and git-flow pass; in manual mode it only opens it."
        confirmLabel="Open sync pull request"
        pending={syncing}
        disabled={blocked}
      >
        <div className="space-y-2 text-sm">
          {!preview && !error && <p className="flex items-center gap-2 text-secondary"><Loader2 className="size-4 animate-spin" aria-hidden="true" /> Comparing develop with the stable branch…</p>}
          {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
          {preview && !preview.develop && <p>The repository has no develop branch.</p>}
          {preview?.open && <p>A back-merge is already open: PR #{preview.open.pr_number} ({preview.open.status}).</p>}
          {preview && preview.develop && !preview.open && behind.length === 0 && <p>The host lists no commit of <span className="font-mono">{preview.stable}</span> missing from develop.</p>}
          {preview && behind.length > 0 && (
            <>
              <p>The host lists {behind.length} {behind.length === 1 ? "commit" : "commits"} of <span className="font-mono">{preview.stable}</span> missing from develop{preview.branch ? <> — the branch would be <span className="font-mono">{preview.branch}</span></> : null}:</p>
              <ul className="space-y-0.5 font-mono text-[13px]">
                {behind.slice(0, SHOWN).map((m) => <li key={m.sha} className="truncate">{m.sha.slice(0, 7)} {m.subject}</li>)}
              </ul>
              {behind.length > SHOWN && <p className="text-[13px] text-secondary">… and {behind.length - SHOWN} more</p>}
            </>
          )}
        </div>
      </ConfirmDialog>
    </div>
  );
}
