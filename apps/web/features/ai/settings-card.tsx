"use client";

import { Check, Sparkles } from "lucide-react";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import type { AiSettingsRow } from "@/lib/v1";
import { removeAiKey, saveAiSettings } from "./actions";

const number = new Intl.NumberFormat("en-US");

export function AiSettingsCard({ initial, canManage }: { initial: AiSettingsRow | null; canManage: boolean }) {
  const [view, setView] = useState(initial);
  const [enabled, setEnabled] = useState(!!initial?.enabled);
  const [provider, setProvider] = useState(initial?.provider ?? "xai");
  const [model, setModel] = useState(initial?.model ?? "");
  const [limit, setLimit] = useState(String(initial?.monthly_token_limit ?? 0));
  const [key, setKey] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  if (!view) return null;

  const info = view.providers.find((p) => p.name === provider);
  const tokens = Number.parseInt(limit || "0", 10);

  const save = () =>
    start(async () => {
      setError(null);
      const r = await saveAiSettings({ enabled, provider, model: model.trim(), monthly_token_limit: Number.isFinite(tokens) ? tokens : 0, api_key: key.trim() ? key.trim() : null });
      if (!r.ok) { setError(r.error); return; }
      setView(r.data);
      setKey("");
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    });

  const forget = () =>
    start(async () => {
      setError(null);
      const r = await removeAiKey();
      if (!r.ok) { setError(r.error); return; }
      setView(r.data);
      setEnabled(false);
    });

  return (
    <Panel>
      <PanelHeader title={<><Sparkles className="size-4 text-secondary" strokeWidth={1.75} /> AI</>} description="Suggestions from a model, always shown for review before anything is applied. Off until an admin adds the organization's own API key; repository content is masked before it is sent." />
      <PanelBody className="space-y-4 text-sm">
        {canManage ? (
          <>
            <SegmentedControl<"on" | "off"> label="AI" value={enabled ? "on" : "off"} onChange={(v) => setEnabled(v === "on")} options={[{ id: "on", label: "On" }, { id: "off", label: "Off" }]} className="max-w-xs" />
            {view.has_key && !enabled && <p role="note" className="text-[13px] text-status-warn">A key is saved, but AI features stay off until AI is turned on and saved.</p>}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Field label="Provider">
                <Select aria-label="Provider" value={provider} onChange={setProvider} options={view.providers.map((p) => ({ value: p.name, label: p.name === "xai" ? "xAI Grok" : p.name }))} />
              </Field>
              <Field label="Model" hint={`Empty uses ${view.effective_model || info?.default_model || "the provider's default"}.`}>
                <Input value={model} onChange={(e) => setModel(e.target.value)} placeholder={info?.default_model} className="font-mono" list="ai-models" />
                <datalist id="ai-models">{info?.models.map((m) => <option key={m} value={m} />)}</datalist>
              </Field>
              <Field label="API key" hint={view.has_key ? `Stored, ending in ${view.key_hint}. Paste a new one to replace it.` : "Write-only: it is sealed and never shown again."}>
                <Input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} placeholder={view.has_key ? "••••••••" : "xai-…"} className="font-mono" />
              </Field>
              <Field label="Monthly token limit" hint="0 means no limit.">
                <Input type="number" min={0} value={limit} onChange={(e) => setLimit(e.target.value)} />
              </Field>
            </div>
            <div className="flex items-center gap-3">
              <Button size="sm" disabled={pending} onClick={save}>{saved ? <Check className="size-3.5" strokeWidth={2.5} /> : null} {pending ? "Saving…" : saved ? "Saved" : "Save"}</Button>
              {view.has_key && <Button size="sm" variant="destructive" disabled={pending} onClick={forget}>Remove key</Button>}
            </div>
          </>
        ) : (
          <p>{view.available ? `On — ${view.effective_model}` : "Off"}</p>
        )}
        <p className="text-[13px] text-secondary">
          This month: <span className="text-foreground">{number.format(view.usage.total)}</span> tokens in {number.format(view.usage.calls)} call{view.usage.calls === 1 ? "" : "s"}
          {view.monthly_token_limit ? <> of {number.format(view.monthly_token_limit)}</> : null}.
        </p>
        {view.sandbox && (
          <p className="text-[13px] text-secondary">
            Fix with AI sandbox:{" "}
            {view.sandbox.status === "ready" ? (
              <span className="text-foreground">Ready{view.sandbox.isolation && ` · ${view.sandbox.isolation}`}</span>
            ) : (
              <span className="text-foreground">Unavailable — {view.sandbox.reason}. The Fix with AI buttons stay hidden until a worker&apos;s sandbox is ready.</span>
            )}
          </p>
        )}
        {view.sandbox?.network && <p className="text-[13px] text-secondary">Fix with AI network: <span className="text-foreground">{view.sandbox.network}</span>.</p>}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
    </Panel>
  );
}
