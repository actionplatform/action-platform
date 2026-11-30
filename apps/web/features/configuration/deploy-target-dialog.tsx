"use client";

import { Cloud, Package } from "lucide-react";
import { useState } from "react";
import { BrandIcon } from "@/components/ui/brand-icon";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type { Held } from "@/lib/types";
import type { DeployTargetList, DeployTargetRow } from "@/lib/v1";
import { addDeployTarget, updateDeployTarget } from "./actions";
import { EMBEDDED, type Form, formOf, kindOf, refusal, requestOf, runnerName } from "./deploy-targets";

type Props = { open: boolean; onClose: () => void; projectId: string; appId: string; data: DeployTargetList; row: DeployTargetRow | null; onSaved: (held: Held | null) => void; release?: boolean };

export function DeployTargetDialog({ open, onClose, projectId, appId, data, row, onSaved, release = true }: Props) {
  const [form, setForm] = useState<Form>(() => formOf(data, row));
  const [named, setNamed] = useState(!!row);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const kind = kindOf(data, form.kind);
  const ci = form.runBy !== "platform";
  const server = ci && !(EMBEDDED as readonly string[]).includes(form.runBy);
  const runners = Array.from(new Set([...data.runners, form.runBy]));
  const blocked = refusal(form, data, row, release);
  const set = (patch: Partial<Form>) => { setForm((f) => ({ ...f, ...patch })); setError(null); };

  const pickKind = (value: string) => {
    const next = kindOf(data, value);
    set({ kind: value, name: named ? form.name : value, overlay: !!next?.overlay });
  };

  const toggle = (scope: string) => set({ stages: form.stages.includes(scope) ? form.stages.filter((s) => s !== scope) : [...form.stages, scope] });

  const submit = async () => {
    setPending(true);
    setError(null);
    const body = requestOf(form, row);
    const r = row ? await updateDeployTarget(projectId, appId, row.name, body) : await addDeployTarget(projectId, appId, body);
    setPending(false);
    if (r.ok) onSaved("held" in r ? r.held : null);
    else setError(r.error);
  };

  const close = () => { if (!pending) onClose(); };

  return (
    <Dialog
      open={open}
      onClose={close}
      title={row ? `Edit ${row.name}` : "Add deploy target"}
      description="Saved to the platform's configuration. Export it to the repository and commit when you are ready."
      footer={<><Button variant="ghost" onClick={close} disabled={pending}>Cancel</Button><Button onClick={submit} disabled={pending || !!blocked}>{pending ? "Saving…" : row ? "Save target" : "Add target"}</Button></>}
    >
      <div className="space-y-4">
        <Field label="Kind">
          <Select
            value={form.kind}
            onChange={pickKind}
            disabled={!!row || pending}
            mono
            aria-label="Kind"
            placeholder="Pick a kind"
            icon={kind?.icon ? <BrandIcon src={kind.icon} title={kind.label} /> : kind?.source === "plugin" ? <Cloud className="size-4" strokeWidth={1.75} /> : <Package className="size-4" strokeWidth={1.75} />}
            options={data.kinds.map((k) => ({ value: k.kind, label: k.label === k.kind ? k.kind : `${k.label} (${k.kind})`, disabled: !k.connected, hint: k.connected ? undefined : (k.reason ?? "not connected") }))}
          />
          {kind && !kind.connected && <span className="mt-1 block text-xs text-secondary">{kind.reason}</span>}
        </Field>
        <Field label="Name" hint="Unique in this app. Deployments are recorded under it.">
          <Input value={form.name} onChange={(e) => { setNamed(true); set({ name: e.target.value }); }} className="font-mono" placeholder={form.kind} disabled={pending} />
        </Field>
        <div>
          <span className="mb-1 block text-xs text-secondary">Scopes</span>
          {data.scopes.length === 0 ? (
            <p className="text-sm text-secondary">This app has no scopes yet; the target will serve every scope it gets.</p>
          ) : (
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Scopes">
              {data.scopes.map((s) => (
                <button key={s} type="button" onClick={() => toggle(s)} aria-pressed={form.stages.includes(s)} disabled={pending || (!release && data.guarded_scopes.includes(s))} title={!release && data.guarded_scopes.includes(s) ? "Criticality medium or above: needs release permission" : undefined} className={cn("h-8 rounded-md border px-2.5 font-mono text-xs", form.stages.includes(s) ? "border-foreground" : "border-border text-secondary hover:border-border-hover")}>{s}</button>
              ))}
            </div>
          )}
          <p className="mt-1 text-xs text-muted-foreground">{form.stages.length === 0 ? "None selected: the target serves every scope." : `Serves ${form.stages.join(", ")} only.`}</p>
        </div>
        <Field label="Runs on">
          <Select value={form.runBy} onChange={(v) => set({ runBy: v })} disabled={pending} aria-label="Runs on" options={runners.map((r) => ({ value: r, label: runnerName(r) }))} />
        </Field>
        {ci && !server && (
          <Field label="Workflow file" hint="The CI starts it on the release tag and follows the run.">
            <Input value={form.workflow} onChange={(e) => set({ workflow: e.target.value })} className="font-mono" placeholder="deploy.yml" disabled={pending} />
          </Field>
        )}
        {server && (
          <Field label="Job">
            <Input value={form.job} onChange={(e) => set({ job: e.target.value })} className="font-mono" disabled={pending} />
          </Field>
        )}
        {ci && (
          <Field label="Version parameter (optional)" hint="The input or build parameter that names the release to ship.">
            <Input value={form.versionParameter} onChange={(e) => set({ versionParameter: e.target.value })} className="font-mono" placeholder="version" disabled={pending} />
          </Field>
        )}
        {kind?.overlay && (
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={form.overlay} onChange={(e) => set({ overlay: e.target.checked })} disabled={pending} />
            <span>Apply the {kind.overlay} overlay<span className="block text-xs text-secondary">{kind.description || "Adds the deploy template, workflow and adapter files as pending changes."}</span></span>
          </label>
        )}
        {(blocked || error) && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error ?? blocked}</div>}
      </div>
    </Dialog>
  );
}
