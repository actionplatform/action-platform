"use client";

import { GitPullRequest } from "lucide-react";
import { useState, useTransition } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import type { ChangeMode } from "@/lib/v1";
import { setChangeFlow } from "./actions";

const SAVED: Record<ChangeMode, string> = {
  automatic: "Saved — applying an overlay or pending changes now merges the pull request once its gates pass.",
  manual: "Saved — applying an overlay or pending changes now stops once the pull request is open.",
};

export function ChangeFlowCard({ initial, canManage }: { initial: ChangeMode | null; canManage: boolean }) {
  const [mode, setMode] = useState(initial);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  if (mode === null) return null;

  const change = (next: ChangeMode) => {
    if (next === mode || pending) return;
    setError(null);
    setNotice(null);
    start(async () => {
      const r = await setChangeFlow(next);
      if (!r.ok) { setError(r.error); return; }
      setMode(r.data);
      setNotice(SAVED[r.data]);
    });
  };

  return (
    <Panel>
      <PanelHeader title={<><GitPullRequest className="size-4 text-secondary" strokeWidth={1.75} /> Applying changes</>} description="The flow the Apply dialog starts with when a deploy overlay or other pending changes go to the repository. Automatic opens the pull request, waits on its CI and merges it through the merge gates; Manual stops once the pull request is open. Each run can still pick the other." />
      <PanelBody className="space-y-2 text-sm">
        {canManage ? (
          <SegmentedControl<ChangeMode> label="Default flow" value={mode} onChange={change} options={[{ id: "automatic", label: "Automatic" }, { id: "manual", label: "Manual" }]} className="max-w-xs" />
        ) : (
          <p>{mode === "automatic" ? "Automatic" : "Manual"}</p>
        )}
        {pending && <p className="text-[13px] text-secondary">Saving…</p>}
        {notice && <p role="status" className="text-[13px] text-foreground">{notice}</p>}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
    </Panel>
  );
}
