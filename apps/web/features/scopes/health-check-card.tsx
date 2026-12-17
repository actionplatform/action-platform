"use client";

import { Activity } from "lucide-react";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { StickyActions } from "@/components/ui/sticky-actions";
import type { ScopeHealthRow } from "@/lib/v1";
import { relativeTime } from "@/lib/time";
import { setHealthCheck } from "./actions";
import { HealthBadge } from "./health-badge";

export function HealthCheckCard({ projectId, appId, health, canManage }: { projectId: string; appId: string; health: ScopeHealthRow; canManage: boolean }) {
  const [url, setUrl] = useState(health.url ?? "");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const save = (next: string | null) => start(async () => {
    setError(null);
    const r = await setHealthCheck(projectId, appId, health.name, next);
    if (!r.ok) setError(r.error);
    else if (next === null) setUrl("");
  });

  return (
    <Panel>
      <PanelHeader title="Health check" aside={<HealthBadge state={health.state} />} />
      <PanelBody className="space-y-3">
        {health.configured ? (
          <p className="text-sm text-secondary">
            {health.checked_at ? <>Last checked <span suppressHydrationWarning>{relativeTime(health.checked_at)}</span>{health.status_code ? <> · answered {health.status_code}</> : null}{health.latency_ms !== null && health.latency_ms !== undefined ? <> in {health.latency_ms} ms</> : null}.</> : "Not checked yet; the platform probes the URL every few minutes."}
            {health.detail && <span className="mt-1 block break-words text-[13px]">{health.detail}</span>}
          </p>
        ) : (
          <p className="text-sm text-secondary">No health check declared. The state stays Unknown; it is never inferred from deployments.</p>
        )}
        {canManage ? (
          <>
            <Field label="Health check URL" hint="An http(s) URL the platform requests every few minutes. 5xx or no answer is down; 4xx or slower than 3 seconds is degraded.">
              <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://api.example.com/health" inputMode="url" className="font-mono" />
            </Field>
            <StickyActions className="flex flex-wrap items-center gap-2">
              <Button size="sm" disabled={pending || !url.trim() || url.trim() === (health.url ?? "")} onClick={() => save(url.trim())}><Activity className="size-3.5" strokeWidth={1.75} /> {pending ? "Saving…" : "Save check"}</Button>
              {health.configured && <Button size="sm" variant="outline" disabled={pending} onClick={() => save(null)}>Remove check</Button>}
            </StickyActions>
          </>
        ) : (
          health.url && <p className="break-all font-mono text-[13px] text-secondary">{health.url}</p>
        )}
        {error && <div className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </PanelBody>
    </Panel>
  );
}
