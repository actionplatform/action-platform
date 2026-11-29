"use client";

import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Select } from "@/components/ui/select";
import { moveApps } from "../actions";
import type { MoveTarget } from "../move-app-dialog";

export type MovableApp = { id: string; name: string };

export function MoveAppsDialog({ open, onClose, onMoved, projectName, apps, targets }: { open: boolean; onClose: () => void; onMoved: () => void; projectName: string; apps: MovableApp[]; targets: MoveTarget[] }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [project, setProject] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const close = () => {
    if (pending) return;
    setSelected([]);
    setProject("");
    setError(null);
    onClose();
  };
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <Dialog
      open={open}
      onClose={close}
      title={`Move apps out of ${projectName}`}
      description="All the selected apps move, or none does. Each keeps its id, scopes and history."
      footer={
        <>
          <Button variant="ghost" onClick={close} disabled={pending}>Cancel</Button>
          <Button
            disabled={pending || selected.length === 0 || !project}
            onClick={() =>
              start(async () => {
                setError(null);
                const r = await moveApps(selected, project);
                if (r.ok) {
                  setSelected([]);
                  setProject("");
                  onMoved();
                } else setError(r.error);
              })
            }
          >
            {pending ? "Moving…" : selected.length > 1 ? `Move ${selected.length} apps` : "Move app"}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {apps.length === 0 ? (
          <p className="text-sm text-secondary">This project has no apps.</p>
        ) : (
          <ul className="max-h-60 space-y-1 overflow-auto" aria-label="Apps to move">
            {apps.map((a) => (
              <li key={a.id}>
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={selected.includes(a.id)} onChange={() => toggle(a.id)} disabled={pending} />
                  {a.name}
                </label>
              </li>
            ))}
          </ul>
        )}
        <label className="block text-sm">
          <span className="mb-1 block text-xs text-secondary">Target project</span>
          <Select value={project} onChange={setProject} placeholder="Select a project" aria-label="Target project" options={targets.map((t) => ({ value: t.id, label: t.name, hint: t.slug }))} />
        </label>
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </div>
    </Dialog>
  );
}
