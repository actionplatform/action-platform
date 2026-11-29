"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import type { Grants } from "@/lib/permissions";
import type { ChangeMode } from "@/lib/v1";
import { startChangeRun } from "./actions";
import { startBlocker } from "./change-runs";

type Props = {
  open: boolean;
  onClose: () => void;
  projectId: string;
  appId: string;
  can: Grants;
  overlay: string | null;
  defaultMode: ChangeMode;
  scopes: string[];
  files?: string[];
};

const ABOUT: Record<ChangeMode, string> = {
  automatic: "One run opens an issue, commits on chore/<issue>-<slug> from the git-flow base, audits git-flow and opens the pull request, then waits on its CI and merges it once CI is green, the reviews are in and git-flow passes. A gate that refuses stops the run at that step with the reason and leaves the pull request open; the rest is then yours.",
  manual: "The run opens the issue, the branch, the commit and the pull request, then stops. Merge it from the app's page once its merge plan is ok, then release and deploy from their pages.",
};

export function ChangeRunDialog({ open, onClose, projectId, appId, can, overlay, defaultMode, scopes, files = [] }: Props) {
  const router = useRouter();
  const [mode, setMode] = useState<ChangeMode>(defaultMode);
  const [release, setRelease] = useState(false);
  const [scope, setScope] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const blocker = startBlocker(can, mode, mode === "automatic" && release);

  const submit = () => start(async () => {
    setError(null);
    const r = await startChangeRun(projectId, appId, { mode, overlay, release: mode === "automatic" && release, scope: scope || null });
    if (!r.ok) { setError(r.error); return; }
    onClose();
    router.push(`/projects/${projectId}/apps/${appId}?run=${r.data.id}`);
  });

  return (
    <Dialog
      open={open}
      onClose={() => { if (!pending) onClose(); }}
      title={overlay ? `Apply the overlay of ${overlay}` : "Apply the pending changes"}
      description={`${overlay ? "The overlay's files join the pending changes. " : ""}The pending changes, and platform.toml when the repository's copy differs, reach the repository through the code host's API and a pull request.`}
      footer={<><Button variant="ghost" onClick={onClose} disabled={pending}>Cancel</Button><Button onClick={submit} disabled={pending || !!blocker}>{pending ? "Starting…" : mode === "automatic" ? "Apply and merge" : "Commit and open PR"}</Button></>}
    >
      <div className="space-y-3 text-sm">
        <SegmentedControl<ChangeMode> label="Flow" value={mode} onChange={setMode} options={[{ id: "automatic", label: "Automatic" }, { id: "manual", label: "Manual" }]} />
        <p className="text-[13px] text-secondary">{ABOUT[mode]}</p>
        {mode === "automatic" && (
          <div className="space-y-2 rounded-md border border-border p-3">
            <label className="flex items-center gap-2"><input type="checkbox" checked={release} onChange={(e) => setRelease(e.target.checked)} /> Then release (patch)</label>
            {release && (
              <div className="space-y-1.5">
                <div className="text-xs text-secondary">and deploy to</div>
                <Select value={scope} onChange={setScope} aria-label="Deploy scope" options={[{ value: "", label: "No deploy" }, ...scopes.map((s) => ({ value: s, label: s }))]} />
                <p className="text-xs text-secondary">The release is cut from the base branch once the pull request is merged{scope ? `; the deploy to ${scope} starts once its readiness passes` : ""}.</p>
              </div>
            )}
          </div>
        )}
        {files.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {files.slice(0, 12).map((f) => <span key={f} className="inline-flex h-5 items-center rounded border border-border bg-background px-1.5 font-mono text-[11px]">{f}</span>)}
            {files.length > 12 && <span className="text-[11px] text-muted-foreground">+{files.length - 12}</span>}
          </div>
        )}
        {blocker && <p className="text-[13px] text-secondary">{blocker}</p>}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{error}</div>}
      </div>
    </Dialog>
  );
}
