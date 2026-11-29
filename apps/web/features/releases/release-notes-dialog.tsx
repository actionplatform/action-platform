"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import type { AiTaskOutcomeRow } from "@/lib/v1";
import { AiSuggestion, AiUnavailable, type AiStatus } from "@/features/ai";
import { releaseNotes } from "@/features/releases/actions";

type Preview = { resultId: string; body: string };

export function ReleaseNotesDialog({ projectId, appId, tag, gitOnly = false, ai, onClose }: { projectId: string; appId: string; tag: string | null; gitOnly?: boolean; ai: AiStatus; onClose: () => void }) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [writing, setWriting] = useState(false);
  const [written, setWritten] = useState<string | null>(null);

  useEffect(() => {
    setPreview(null);
    setError(null);
    setWritten(null);
  }, [tag]);

  const previewed = useCallback(
    (result: AiTaskOutcomeRow) => {
      if (!tag || !result.result_id) return;
      const resultId = result.result_id;
      setError(null);
      setPreview(null);
      releaseNotes(projectId, appId, tag, resultId, true).then((r) => {
        if (r.ok) setPreview({ resultId, body: r.data.body });
        else setError(r.error);
      });
    },
    [projectId, appId, tag],
  );

  const write = () => {
    if (!tag || !preview) return;
    setWriting(true);
    releaseNotes(projectId, appId, tag, preview.resultId, false).then((r) => {
      setWriting(false);
      if (r.ok) setWritten(r.data.url ?? tag);
      else setError(r.error);
    });
  };

  return (
    <Dialog
      open={tag !== null}
      onClose={onClose}
      title={tag ? `Release notes for ${tag}` : ""}
      description="Written by your organization's AI provider from this release's changelog, commits, pull requests and issues. Each bullet cites the changes it comes from; bullets that cite none are left out."
      icon={<Sparkles className="size-4" strokeWidth={1.75} />}
      className="max-w-2xl"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={writing}>Close</Button>
          <Button onClick={write} disabled={!ai.available || !preview || writing || written !== null} aria-busy={writing || undefined}>
            {writing && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
            {writing ? "Writing…" : "Write to the release"}
          </Button>
        </>
      }
    >
      {tag && (
        <div className="space-y-3">
          {!ai.available && <AiUnavailable reason={ai.reason} />}
          {ai.available && gitOnly && <p role="note" className="text-[13px] text-secondary">{tag} is a git tag with no release on the code host. Notes can be generated, but writing them needs a release there.</p>}
          {ai.available && <AiSuggestion projectId={projectId} appId={appId} task="release_notes" available params={{ tag }} label="Generate notes" onResult={previewed} />}
          {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
          {preview && (
            <div className="space-y-1">
              <p className="text-[12px] text-secondary">The release body on the code host, the conventional changelog kept below the notes. CHANGELOG.md is not changed.</p>
              <pre className="max-h-80 overflow-auto rounded-md border border-border bg-background p-3 font-mono text-xs whitespace-pre-wrap">{preview.body}</pre>
            </div>
          )}
          {written && <p role="status" className="text-[13px]">Written to the release{written.startsWith("http") ? <> · <a href={written} target="_blank" rel="noopener noreferrer" className="underline underline-offset-4">view it</a></> : null}.</p>}
        </div>
      )}
    </Dialog>
  );
}
