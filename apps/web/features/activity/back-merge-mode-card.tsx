"use client";

import { GitMerge } from "lucide-react";
import { useState, useTransition } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import type { BackMergeMode } from "@/lib/v1";
import { setBackMergeMode } from "./actions";

export function BackMergeModeCard({ initial, canManage }: { initial: BackMergeMode | null; canManage: boolean }) {
  const [mode, setMode] = useState(initial);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  if (mode === null) return null;

  const change = (next: BackMergeMode) => {
    if (next === mode || pending) return;
    setError(null);
    setNotice(null);
    start(async () => {
      const r = await setBackMergeMode(next);
      if (!r.ok) { setError(r.error); return; }
      setMode(r.data);
      setNotice(r.data === "auto" ? "Saved — the platform merges each sync pull request once its gates pass." : "Saved — the platform opens each sync pull request and leaves the merge to you.");
    });
  };

  return (
    <Panel>
      <PanelHeader title={<><GitMerge className="size-4 text-secondary" strokeWidth={1.75} /> Back-merge into develop</>} description="After the platform merges into main or master, or cuts a stable release there, it opens a chore/sync pull request from it into develop. Auto merges it once CI, reviews and git-flow pass; manual only opens it." />
      <PanelBody className="space-y-2 text-sm">
        {canManage ? (
          <SegmentedControl<BackMergeMode> label="Back-merge mode" value={mode} onChange={change} options={[{ id: "auto", label: "Auto" }, { id: "manual", label: "Manual" }]} className="max-w-xs" />
        ) : (
          <p>{mode === "auto" ? "Auto" : "Manual"}</p>
        )}
        {pending && <p className="text-[13px] text-secondary">Saving…</p>}
        {notice && <p role="status" className="text-[13px] text-foreground">{notice}</p>}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
    </Panel>
  );
}
