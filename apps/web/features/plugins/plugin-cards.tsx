"use client";

import { AlertCircle, AlertTriangle, Check, Settings2, X, Zap } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { savePluginOptions, testPluginConnection } from "./actions";
import { ConnectionFixPromptButton } from "./fix-prompt";
import { checkState, filled, insecureUrl, trustCondition, type ConnectionCheck, type Tone } from "./connection-status";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { Hint } from "@/components/ui/hint";
import { PageFooter } from "@/components/ui/data-table";
import { Dialog } from "@/components/ui/dialog";
import { PluginIcon } from "@/components/ui/plugin-icon";
import { Field, Input } from "@/components/ui/input";
import { CARD_PER, CARD_PER_PAGE } from "@/lib/page";
import type { Result } from "@/lib/result";
import { usePaged } from "@/lib/use-paged";
import { cn } from "@/lib/utils";

export type PluginOption = {
  key: string;
  label: string;
  kind: string;
  help: string;
  required: boolean;
  action_label?: string;
  action_url?: string;
  action_copy?: string;
  default?: string;
};
export type PluginCardData = {
  slug: string;
  name: string;
  version: string;
  description: string;
  error: string | null;
  options: PluginOption[];
  values: Record<string, unknown>;
  secrets?: string[];
  checks?: boolean;
  latest?: string;
  update_available?: boolean;
  check?: ConnectionCheck | null;
};

export type PluginCardActions = {
  save: (slug: string, values: Record<string, unknown>) => Promise<Result<null>>;
  test: (slug: string) => Promise<Result<ConnectionCheck>>;
};

const PAGE_KEY = "plugins";

const PLUGIN_ACTIONS: PluginCardActions = { save: savePluginOptions, test: testPluginConnection };

const TONES: Record<Tone, string> = {
  ok: "border-status-ok/30 bg-status-ok/10 text-status-ok",
  bad: "border-status-bad/30 bg-status-bad/10 text-status-bad",
  warn: "border-status-warn/30 bg-status-warn/10 text-status-warn",
  neutral: "border-border text-secondary",
};

function stored(plugin: PluginCardData, key: string): boolean {
  return (plugin.secrets ?? []).includes(key);
}

function configured(plugin: PluginCardData): boolean {
  return plugin.options
    .filter((o) => o.required)
    .every(
      (o) =>
        stored(plugin, o.key) ||
        (plugin.values[o.key] !== undefined && plugin.values[o.key] !== ""),
    );
}

export function PluginCards({
  plugins,
  canManage,
  organization = "",
  issuerHost = "",
  actions,
}: {
  plugins: PluginCardData[];
  canManage: boolean;
  organization?: string;
  issuerHost?: string;
  actions?: PluginCardActions;
}) {
  const handlers = actions ?? PLUGIN_ACTIONS;
  const [editing, setEditing] = useState<PluginCardData | null>(null);
  const [tested, setTested] = useState<Record<string, ConnectionCheck>>({});
  const [testing, setTesting] = useState<string | null>(null);
  const [testError, setTestError] = useState<Record<string, string>>({});
  const router = useRouter();
  const page = usePaged(plugins, PAGE_KEY, CARD_PER);

  const test = async (slug: string) => {
    setTesting(slug);
    setTestError((e) => ({ ...e, [slug]: "" }));
    const r = await handlers.test(slug);
    setTesting(null);
    if (r.ok) {
      setTested((t) => ({ ...t, [slug]: r.data }));
      router.refresh();
    } else {
      setTestError((e) => ({ ...e, [slug]: r.error }));
    }
  };

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {page.items.map((p) => {
          const filledIn = p.error === null && configured(p);
          const check = tested[p.slug] ?? p.check ?? null;
          const verified = filledIn && !!p.checks;
          const live = verified ? checkState(check) : null;
          const state =
            p.error !== null
              ? { label: "Failed to load", tone: "bad" as Tone }
              : p.options.length === 0
                ? { label: "Installed", tone: "ok" as Tone }
                : live ?? (filledIn ? { label: "Configured", tone: "ok" as Tone } : { label: "Not configured", tone: "neutral" as Tone });
          const warning = verified && check?.status === "connected" ? check.facts.warning : undefined;
          const facts = verified && check?.status === "connected" ? [check.facts.version, check.facts.projects ? `${check.facts.projects} projects` : ""].filter(Boolean).join(" · ") : "";
          return (
            <section
              key={p.slug}
              aria-labelledby={`plugin-${p.slug}`}
              className="flex flex-col rounded-[8px] border border-border bg-sidebar p-4 transition-colors hover:border-border-hover"
            >
              <div className="flex flex-wrap items-center gap-x-2.5 gap-y-2">
                <PluginIcon slug={p.slug} />
                <h3
                  id={`plugin-${p.slug}`}
                  className="min-w-0 text-[18px] font-semibold leading-6"
                >
                  {p.name}
                </h3>
                {p.description && <Hint text={p.description} />}
                <span
                  className={cn(
                    "ml-auto inline-flex h-6 min-w-0 max-w-full items-center gap-1 rounded-full border px-2 text-[12px] font-medium",
                    TONES[state.tone],
                  )}
                >
                  {state.tone === "ok" && (
                    <Check
                      className="size-3 shrink-0"
                      strokeWidth={2.5}
                      aria-hidden="true"
                    />
                  )}
                  {state.tone === "bad" && (
                    <AlertCircle
                      className="size-3 shrink-0"
                      strokeWidth={2.5}
                      aria-hidden="true"
                    />
                  )}
                  <span className="truncate">{state.label}</span>
                </span>
              </div>
              <p className="mt-2 font-mono text-[13px] text-secondary">
                {p.slug}
              </p>
              {p.error !== null && (
                <p className="mt-2 text-[13px] text-status-bad">{p.error}</p>
              )}
              {facts && <p className="mt-2 text-[13px] text-secondary">{facts}</p>}
              {verified && check && (check.status === "unauthorized" || check.status === "error") && check.detail && (
                <p className="mt-2 break-words text-[13px] text-status-bad">{check.detail}</p>
              )}
              {verified && check?.steps && check.steps.length > 0 && <CheckSteps steps={check.steps} />}
              {warning && (
                <p className="mt-2 flex items-start gap-1.5 text-[13px] text-status-warn">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
                  {warning}
                </p>
              )}
              {verified && check?.status === "unauthorized" && p.slug === "aws-lambda" && organization && (
                <TrustPolicyHint organization={organization} host={issuerHost} />
              )}
              {testError[p.slug] && (
                <p role="alert" className="mt-2 text-[13px] text-status-bad">{testError[p.slug]}</p>
              )}

              <div className="mt-auto flex flex-col gap-2 pt-4">
                {p.options.length > 0 && p.error === null && canManage && (
                  <div className="flex gap-2">
                    <Button
                      variant={filledIn && (!p.checks || check?.status === "connected") ? "outline" : "default"}
                      className="h-10 flex-1"
                      onClick={() => setEditing(p)}
                    >
                      <Settings2
                        className="size-4"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />{" "}
                      Configure
                    </Button>
                    {p.checks && filledIn && (
                      <Button
                        variant="outline"
                        className="h-10"
                        disabled={testing === p.slug}
                        onClick={() => test(p.slug)}
                      >
                        <Zap className="size-4" strokeWidth={1.75} aria-hidden="true" />{" "}
                        {testing === p.slug ? "Testing…" : "Test"}
                      </Button>
                    )}
                  </div>
                )}
                {!actions && verified && check && (check.status === "unauthorized" || check.status === "error") && (
                  <ConnectionFixPromptButton slug={p.slug} name={p.name} />
                )}
                <div className="flex h-6 items-center gap-2 text-[13px] text-muted-foreground">
                  {p.version ? `v${p.version}` : ""}
                  {p.update_available && p.latest && (
                    <span className="rounded-full border border-status-warn/30 px-2 text-[12px] text-status-warn">Update available · v{p.latest}</span>
                  )}
                </div>
              </div>
            </section>
          );
        })}
      </div>

      {plugins.length > 0 && (
        <div className="mt-4 overflow-hidden rounded-lg border border-border bg-surface">
          <PageFooter paging={page} noun={["plugin", "plugins"]} pageKey={PAGE_KEY} sizes={CARD_PER_PAGE} shown={page.items.length} />
        </div>
      )}

      {editing && (
        <PluginOptionsDialog
          plugin={editing}
          save={handlers.save}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            router.refresh();
          }}
        />
      )}
    </>
  );
}

function CheckSteps({ steps }: { steps: { step: string; ok: boolean }[] }) {
  return (
    <ol aria-label="Check steps" className="mt-2 space-y-1">
      {steps.map((s) => (
        <li key={s.step} className={cn("flex items-center gap-1.5 text-[13px]", s.ok ? "text-status-ok" : "text-status-bad")}>
          {s.ok ? <Check className="size-3.5 shrink-0" strokeWidth={2.5} aria-hidden="true" /> : <X className="size-3.5 shrink-0" strokeWidth={2.5} aria-hidden="true" />}
          <span className="min-w-0 break-words">{s.step}</span>
          <span className="sr-only">{s.ok ? "passed" : "failed"}</span>
        </li>
      ))}
    </ol>
  );
}

function TrustPolicyHint({ organization, host }: { organization: string; host: string }) {
  const condition = trustCondition(organization, host || "<issuer host>");
  return (
    <div className="mt-3 rounded-md border border-border-subtle bg-background p-3">
      <p className="text-[13px] text-secondary">
        The role&apos;s trust policy does not allow this organization. In its sts:AssumeRoleWithWebIdentity and sts:TagSession statements, add these values to the
        StringLike conditions, or deploy the connect stack again for <span className="font-mono">{organization}</span>.
      </p>
      <div className="relative mt-2">
        <div className="absolute right-1 top-1">
          <CopyButton text={condition} label="Copy condition" size="icon" />
        </div>
        <pre className="overflow-x-auto p-2 pr-10 font-mono text-xs leading-5 text-secondary">{condition}</pre>
      </div>
    </div>
  );
}

function PluginOptionsDialog({
  plugin,
  save,
  onClose,
  onSaved,
}: {
  plugin: PluginCardData;
  save: PluginCardActions["save"];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [values, setValues] = useState<Record<string, unknown>>(() =>
    Object.fromEntries(
      plugin.options.map((o) => [
        o.key,
        plugin.values[o.key] ?? (o.kind === "bool" ? false : ""),
      ]),
    ),
  );
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const act = (o: PluginOption) => {
    const copy = o.action_copy
      ? navigator.clipboard.writeText(o.action_copy)
      : null;
    const url = filled(o.action_url ?? "", values);
    if (url) window.open(url, "_blank", "noopener,noreferrer");
    copy?.then(() => setCopied(o.key)).catch(() => undefined);
  };
  const hasSecret = plugin.options.some((o) => o.kind === "secret");
  const missing = plugin.options.filter(
    (o) =>
      o.required &&
      o.kind !== "bool" &&
      !stored(plugin, o.key) &&
      !String(values[o.key] ?? "").trim(),
  );

  const submit = () => {
    setError(null);
    start(async () => {
      const r = await save(plugin.slug, values);
      if (r.ok) onSaved();
      else setError(r.error);
    });
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title={`Configure ${plugin.name}`}
      description={plugin.description || undefined}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={pending || missing.length > 0}>
            {pending ? "Saving…" : "Save"}
          </Button>
        </>
      }
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (missing.length === 0) submit();
        }}
      >
        {plugin.options.map((o) =>
          o.kind === "bool" ? (
            <label key={o.key} className="flex items-start gap-2.5 text-sm">
              <input
                type="checkbox"
                checked={!!values[o.key]}
                onChange={(e) =>
                  setValues({ ...values, [o.key]: e.target.checked })
                }
                className="mt-0.5"
              />
              <span>
                <span className="block">{o.label}</span>
                {o.help && (
                  <span className="block text-xs text-muted-foreground">
                    {o.help}
                  </span>
                )}
              </span>
            </label>
          ) : (
            <Field
              key={o.key}
              label={o.required ? o.label : `${o.label} (optional)`}
              hint={o.help || undefined}
            >
              <Input
                type={
                  o.kind === "secret"
                    ? "password"
                    : o.kind === "url"
                      ? "url"
                      : "text"
                }
                value={String(values[o.key] ?? "")}
                onChange={(e) =>
                  setValues({ ...values, [o.key]: e.target.value })
                }
                placeholder={
                  o.kind === "secret" && stored(plugin, o.key)
                    ? "Saved — type a new value to replace it"
                    : o.default
                      ? o.default
                      : o.kind === "url"
                        ? "https://"
                        : undefined
                }
                autoComplete="off"
              />
              {o.kind === "url" && hasSecret && insecureUrl(String(values[o.key] ?? "")) && (
                <p className="mt-2 flex items-start gap-1.5 text-xs text-status-warn">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
                  {insecureUrl(String(values[o.key] ?? ""))}
                </p>
              )}
              {o.action_url && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  disabled={filled(o.action_url, values) === null}
                  onClick={() => act(o)}
                >
                  {o.action_label || "Open"}
                </Button>
              )}
              {copied === o.key && (
                <p className="mt-2 text-xs text-muted-foreground">
                  Command copied — paste it there and press Enter.
                </p>
              )}
            </Field>
          ),
        )}
        {error && (
          <p role="alert" className="text-sm text-status-bad">
            {error}
          </p>
        )}
      </form>
    </Dialog>
  );
}
