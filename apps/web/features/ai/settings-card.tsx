"use client";

import { Check, Sparkles } from "lucide-react";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { StickyActions } from "@/components/ui/sticky-actions";
import type { AiSettingsRow } from "@/lib/v1";
import { removeAiKey, saveAiSettings } from "./actions";

const number = new Intl.NumberFormat("en-US");

type Mode = "ci" | "sandbox";

const MODES: Record<Mode, string> = {
  ci: "CI mode: the agent reads and writes the app's files through the code host and nothing runs on the platform. The platform opens an issue and a draft pull request, the app's CI tests it, and it is marked ready for review once CI is green; when CI fails the agent tries again, 3 attempts in all. A fix that needs a lockfile regenerated is left to Open fix PR.",
  sandbox: "Sandbox mode: the agent runs the app's install, build, test and lint commands and its package manager's relock in a sandbox on the platform's worker, and the platform opens the pull request only when the app's tests pass there. Needs a worker whose sandbox is ready.",
};

export function AiSettingsCard({ initial, canManage }: { initial: AiSettingsRow | null; canManage: boolean }) {
  const [view, setView] = useState(initial);
  const [enabled, setEnabled] = useState(!!initial?.enabled);
  const [provider, setProvider] = useState(initial?.provider ?? "xai");
  const [model, setModel] = useState(initial?.model ?? "");
  const [mode, setMode] = useState<Mode>(initial?.mode ?? "ci");
  const [limit, setLimit] = useState(String(initial?.monthly_token_limit ?? 0));
  const [key, setKey] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  if (!view) return null;

  const info = view.providers.find((p) => p.name === provider);
  const tokens = Number.parseInt(limit || "0", 10);
  const sandboxReady = view.sandbox?.status === "ready";
  const modes: Mode[] = sandboxReady || view.mode === "sandbox" ? ["ci", "sandbox"] : ["ci"];

  const save = () =>
    start(async () => {
      setError(null);
      const r = await saveAiSettings({ enabled, provider, model: model.trim(), mode, monthly_token_limit: Number.isFinite(tokens) ? tokens : 0, api_key: key.trim() ? key.trim() : null });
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
            <div className="space-y-2">
              <SegmentedControl<Mode> label="Fix with AI mode" value={mode} onChange={setMode} options={modes.map((m) => ({ id: m, label: m === "ci" ? "CI" : "Sandbox" }))} className="max-w-xs" />
              <p className="text-[13px] text-secondary">{MODES[mode]}</p>
              {!modes.includes("sandbox") && <p className="text-[13px] text-secondary">Sandbox mode is offered once a worker&apos;s sandbox is ready.</p>}
            </div>
            <StickyActions className="-mx-5 flex items-center gap-3 px-5">
              <Button size="sm" disabled={pending} onClick={save}>{saved ? <Check className="size-3.5" strokeWidth={2.5} /> : null} {pending ? "Saving…" : saved ? "Saved" : "Save"}</Button>
              {view.has_key && <Button size="sm" variant="destructive" disabled={pending} onClick={forget}>Remove key</Button>}
            </StickyActions>
          </>
        ) : (
          <p>{view.available ? `On — ${view.effective_model} · Fix with AI in ${view.mode === "sandbox" ? "sandbox" : "CI"} mode` : "Off"}</p>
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
              <span className="text-foreground">Unavailable — {view.sandbox.reason}. {view.mode === "sandbox" ? "Fix with AI cannot run in sandbox mode until a worker's sandbox is ready; CI mode needs none." : "CI mode needs none."}</span>
            )}
          </p>
        )}
        {view.sandbox?.network && <p className="text-[13px] text-secondary">Fix with AI network: <span className="text-foreground">{view.sandbox.network}</span>.</p>}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
    </Panel>
  );
}
