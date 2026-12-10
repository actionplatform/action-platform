"use client";

import { Download } from "lucide-react";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { HubInstallPlan } from "@/lib/api/hub";
import { installItem, previewInstall } from "./actions";
import { actionLabel, formatSize } from "./hub-item";

export function InstallPanel({ itemId, version, targets }: { itemId: string; version: string | null; targets: string[] }) {
  const [target, setTarget] = useState(targets[0] ?? "claude");
  const [plan, setPlan] = useState<HubInstallPlan | null>(null);
  const [done, setDone] = useState<HubInstallPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const verb = actionLabel([target]);

  const change = (value: string) => {
    setTarget(value);
    setPlan(null);
    setDone(null);
    setError(null);
  };

  const preview = () =>
    start(async () => {
      setError(null);
      setDone(null);

      const r = await previewInstall(itemId, target, version ?? undefined);

      if (r.ok) setPlan(r.data);
      else setError(r.error);
    });

  const run = () =>
    start(async () => {
      setError(null);

      const r = await installItem(itemId, target, version ?? undefined);

      if (r.ok) {
        setDone(r.data);
        setPlan(null);
      } else setError(r.error);
    });

  if (!version) {
    return (
      <section aria-labelledby="hub-install" className="rounded-lg border border-border bg-surface p-4">
        <h2 id="hub-install" className="text-sm font-semibold">Install</h2>
        <p className="mt-2 text-sm text-secondary">No version has been published yet.</p>
      </section>
    );
  }

  return (
    <section aria-labelledby="hub-install" className="rounded-lg border border-border bg-surface p-4">
      <h2 id="hub-install" className="text-sm font-semibold">{verb === "Export" ? "Export" : "Install"} {version}</h2>

      <div className="mt-3 space-y-3">
        <label className="block text-sm">
          <span className="mb-1 block text-xs text-secondary">Target</span>
          {targets.length > 0 ? (
            <Select aria-label="Target" size="lg" value={target} onChange={change} options={targets.map((t) => ({ value: t, label: t }))} />
          ) : (
            <Input value={target} onChange={(e) => change(e.target.value)} className="h-10 rounded-md border border-border bg-transparent" />
          )}
        </label>

        {plan && (
          <div aria-live="polite" className="rounded-md border border-border-subtle p-3 text-sm">
            <p className="text-secondary">{plan.files.length} {plan.files.length === 1 ? "file" : "files"}, {formatSize(plan.size)}, written for {plan.target}.</p>
            <ul className="mt-2 max-h-40 space-y-1 overflow-auto font-mono text-xs text-secondary">{plan.files.map((f) => <li key={f}>{f}</li>)}</ul>
          </div>
        )}

        {done && <p role="status" className="flex items-center gap-2 text-sm"><Badge tone="success">Done</Badge>{done.version} recorded for {done.target}.</p>}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}

        <div className="flex gap-2">
          <Button variant="outline" onClick={preview} disabled={pending || !target.trim()}>Preview</Button>
          <Button onClick={run} loading={pending} disabled={!plan || pending}><Download aria-hidden className="size-4" strokeWidth={1.75} />{verb}</Button>
        </div>
      </div>
    </section>
  );
}
