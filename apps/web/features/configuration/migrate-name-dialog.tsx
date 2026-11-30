"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Select } from "@/components/ui/select";
import type { DeployTargetRow, NameMoveRow } from "@/lib/v1";
import { migrateName } from "./actions";

type Props = { open: boolean; onClose: () => void; projectId: string; appId: string; target: DeployTargetRow };

export function MigrateNameDialog({ open, onClose, projectId, appId, target }: Props) {
  const router = useRouter();
  const scopes = target.legacy_names ?? [];
  const [scope, setScope] = useState(scopes[0] ?? "");
  const [plan, setPlan] = useState<NameMoveRow | null>(null);
  const [queued, setQueued] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const pick = (value: string) => { setScope(value); setPlan(null); setError(null); };

  const preview = () => start(async () => {
    setError(null);
    const r = await migrateName(projectId, appId, target.name, scope, true);
    if (r.ok) setPlan(r.data); else { setPlan(null); setError(r.error); }
  });

  const migrate = () => start(async () => {
    setError(null);
    const r = await migrateName(projectId, appId, target.name, scope, false);
    if (!r.ok) { setError(r.error); return; }
    setQueued(r.data.job ?? null);
    router.refresh();
  });

  return (
    <Dialog
      open={open}
      onClose={() => { if (!pending) onClose(); }}
      title={`Migrate the name of ${target.name}`}
      description="The scope's current release is deployed under the app's own prefix, without the project, and its health checked; that deployment becomes the URL the platform records. Only then are the resources under the old name deleted. Refused while they hold data or own a custom domain."
      footer={queued ? <Button onClick={onClose}>Close</Button> : (
        <>
          <Button variant="ghost" onClick={onClose} disabled={pending}>Cancel</Button>
          {plan ? <Button variant="danger" onClick={migrate} disabled={pending}>{pending ? "Starting…" : "Migrate name"}</Button> : <Button onClick={preview} disabled={pending || !scope}>{pending ? "Checking…" : "Preview"}</Button>}
        </>
      )}
    >
      <div className="space-y-3 text-sm">
        {scopes.length > 1 && <Select value={scope} onChange={pick} aria-label="Scope" options={scopes.map((s) => ({ value: s, label: s }))} />}
        {scopes.length === 1 && <p>Scope <span className="font-mono">{scope}</span></p>}
        {plan && (
          <div className="space-y-2 rounded-md border border-border p-3">
            <p><span className="font-mono">{plan.old_prefix}</span> → <span className="font-mono">{plan.new_prefix}</span></p>
            <ul className="space-y-1 text-[13px]" aria-label="Targets to migrate">
              {plan.targets.map((t) => (
                <li key={t.target}>
                  <span className="font-mono">{t.target}</span> {t.version}
                  {Object.entries(t.old ?? {}).map(([k, v]) => <span key={k} className="block text-xs text-secondary">{k}: {v}</span>)}
                </li>
              ))}
            </ul>
          </div>
        )}
        {queued && <p role="status">Migration queued as job <span className="font-mono">{queued}</span>; it shows under Deployments.</p>}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{error}</div>}
      </div>
    </Dialog>
  );
}
