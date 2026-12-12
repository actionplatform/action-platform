"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { Switch } from "@/components/ui/switch";
import type { AppServicesRow } from "@/lib/v1";
import { setService } from "./actions";

export function ServicesPanel({ projectId, appId, services, canConfigure }: { projectId: string; appId: string; services: AppServicesRow; canConfigure: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [, start] = useTransition();
  const enabled = new Set(services.items.map((s) => s.kind));

  const toggle = (kind: string) => {
    setError(null);
    setBusy(kind);
    start(async () => {
      const r = await setService(projectId, appId, kind, !enabled.has(kind));
      setBusy(null);

      if (!r.ok) {
        setError(r.error);
        return;
      }

      router.refresh();
    });
  };

  return (
    <Panel className="mb-6">
      <PanelHeader title="Services" description="What the platform runs for this app. Enabling one records it under [services] in platform.toml." />
      <ul className="divide-y divide-border-subtle">
        {services.available.map((kind) => (
          <li key={kind.kind} className="flex items-start gap-3 px-4 py-3">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium">{kind.name}</span>
                <Badge tone={enabled.has(kind.kind) ? "success" : "neutral"}>{enabled.has(kind.kind) ? "Enabled" : "Off"}</Badge>
              </div>
              {kind.description && <p className="mt-0.5 break-words text-[13px] text-secondary">{kind.description}</p>}
            </div>
            {canConfigure && <Switch on={enabled.has(kind.kind)} label={`Enable ${kind.name}`} busy={busy === kind.kind} disabled={busy !== null} onClick={() => toggle(kind.kind)} />}
          </li>
        ))}
      </ul>
      {error && <p role="alert" className="border-t border-border px-4 py-3 text-sm text-status-bad">{error}</p>}
    </Panel>
  );
}
