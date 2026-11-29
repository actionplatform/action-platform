"use client";

import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Select } from "@/components/ui/select";
import { moveApp } from "./actions";

export type MoveTarget = { id: string; name: string; slug: string };

export function MoveAppDialog({ open, onClose, onMoved, appId, name, targets }: { open: boolean; onClose: () => void; onMoved: (projectId: string) => void; appId: string; name: string; targets: MoveTarget[] }) {
  const [project, setProject] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const close = () => {
    if (pending) return;
    setProject("");
    setError(null);
    onClose();
  };

  return (
    <Dialog
      open={open}
      onClose={close}
      title={`Move ${name} to another project`}
      description="The app keeps its id, scopes, deployments, releases and settings. Only the project changes."
      footer={
        <>
          <Button variant="ghost" onClick={close} disabled={pending}>Cancel</Button>
          <Button
            disabled={pending || !project}
            onClick={() =>
              start(async () => {
                setError(null);
                const r = await moveApp(appId, project);
                if (r.ok) {
                  setProject("");
                  onMoved(r.data.project.id);
                } else setError(r.error);
              })
            }
          >
            {pending ? "Moving…" : "Move app"}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <label className="block text-sm">
          <span className="mb-1 block text-xs text-secondary">Target project</span>
          <Select autoFocus value={project} onChange={setProject} placeholder="Select a project" aria-label="Target project" options={targets.map((t) => ({ value: t.id, label: t.name, hint: t.slug }))} />
        </label>
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </div>
    </Dialog>
  );
}
