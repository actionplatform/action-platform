"use client";

import { KeyRound, MoreHorizontal } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { Cell, DataTable } from "@/components/ui/data-table";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Menu } from "@/components/ui/menu";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import type { RuntimeTokenIssuedRow, RuntimeTokenRow } from "@/lib/v1";
import { issueToken, revokeToken } from "./actions";
import { expiryOf, networksOf, runtimeEnv, tokenState } from "./catalog";

const STATE_TONE = { active: "success", expired: "warning", revoked: "neutral" } as const;

export function TokensTable({ projectId, appId, tokens, scopes, canManage, apiUrl }: { projectId: string; appId: string; tokens: RuntimeTokenRow[]; scopes: string[]; canManage: boolean; apiUrl: string }) {
  const router = useRouter();
  const page = usePaged(tokens);
  const params = useSearchParams();
  const [creating, setCreating] = useState(false);
  const [issued, setIssued] = useState<RuntimeTokenIssuedRow | null>(null);
  const [revoking, setRevoking] = useState<RuntimeTokenRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const wanted = params.get("new") === "1";

  useEffect(() => {
    if (wanted && canManage && scopes.length > 0) setCreating(true);
  }, [wanted, canManage, scopes.length]);

  const closeCreate = () => {
    setCreating(false);

    if (!wanted) return;

    const url = new URL(window.location.href);
    url.searchParams.delete("new");
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
  };

  return (
    <>
      {issued && <IssuedToken token={issued} apiUrl={apiUrl} onDone={() => setIssued(null)} />}
      <DataTable
        headless
        title="Runtime tokens"
        rows={page.items}
        paging={page}
        rowKey={(t) => t.id}
        noun={["token", "tokens"]}
        empty={{ icon: KeyRound, title: "No runtime tokens", text: "Deploys get one on their own; issue one here for local development or another runtime." }}
        columns={[
          { key: "name", label: "Name", width: 20, render: (t) => <Cell><span className="block truncate font-medium">{t.name || t.prefix}</span><span className="block truncate font-mono text-[12px] text-secondary">{t.prefix}…</span></Cell> },
          { key: "scope", label: "Scopes", width: 12, render: (t) => <Cell mono>{t.scope}</Cell> },
          { key: "state", label: "Status", width: 10, render: (t) => <Badge tone={STATE_TONE[tokenState(t)]}>{tokenState(t)}</Badge> },
          { key: "created", label: "Created", width: 14, hideBelow: "lg", render: (t) => <Cell muted>{relativeTime(t.created_at)}</Cell> },
          { key: "expires", label: "Expires", width: 14, hideBelow: "md", render: (t) => <Cell muted>{t.expires_at ? new Date(t.expires_at).toLocaleDateString() : "Never"}</Cell> },
          { key: "used", label: "Last used", width: 22, hideBelow: "md", render: (t) => <Cell muted title={t.last_address ?? undefined}>{t.last_used_at ? `${relativeTime(t.last_used_at)}${t.last_address ? ` · ${t.last_address}` : ""}` : "Never"}</Cell> },
          {
            key: "actions",
            label: "Actions",
            width: 8,
            actions: true,
            render: (t) => canManage && !t.revoked_at ? <Menu label={`Actions for ${t.name || t.prefix}`} items={[{ label: "Revoke", onSelect: () => { setError(null); setRevoking(t); } }]} trigger={({ toggle, open, id }) => <Button size="icon" variant="ghost" aria-label={`Actions for ${t.name || t.prefix}`} title={`Actions for ${t.name || t.prefix}`} aria-haspopup="menu" aria-expanded={open} aria-controls={id} onClick={toggle}><MoreHorizontal className="size-4" strokeWidth={1.75} /></Button>} /> : null,
          },
        ]}
      />
      {creating && (
        <TokenDialog
          projectId={projectId}
          appId={appId}
          scopes={scopes}
          onClose={closeCreate}
          onIssued={(token) => {
            closeCreate();
            setIssued(token);
            router.refresh();
          }}
        />
      )}
      <ConfirmDialog
        open={revoking !== null}
        onClose={() => { if (!pending) setRevoking(null); }}
        title={revoking ? `Revoke ${revoking.name || revoking.prefix}?` : ""}
        description="The next runtime read with it answers 401. This cannot be undone."
        confirmLabel="Revoke token"
        danger
        pending={pending}
        onConfirm={() => start(async () => {
          if (!revoking) return;

          const r = await revokeToken(projectId, appId, revoking.id);

          if (!r.ok) {
            setError(r.error);
            return;
          }

          setRevoking(null);
          router.refresh();
        })}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </ConfirmDialog>
    </>
  );
}

function IssuedToken({ token, apiUrl, onDone }: { token: RuntimeTokenIssuedRow; apiUrl: string; onDone: () => void }) {
  const env = runtimeEnv(token.token, apiUrl);

  return (
    <Panel className="mb-6">
      <PanelHeader title="Token issued" description="Copy it now: it is shown only once. The platform keeps only its digest." />
      <PanelBody className="space-y-3">
        <div className="flex items-start gap-2 rounded-[8px] border border-border bg-background p-3">
          <pre className="min-w-0 flex-1 whitespace-pre-wrap break-all font-mono text-xs">{env}</pre>
          <CopyButton text={env} label="Copy" />
        </div>
        <p className="text-[13px] text-secondary">Set both variables in the runtime; it reads the secrets of <span className="font-mono text-foreground">{token.scope}</span>.</p>
        <Button variant="outline" size="sm" onClick={onDone}>Done</Button>
      </PanelBody>
    </Panel>
  );
}

function TokenDialog({ projectId, appId, scopes, onClose, onIssued }: { projectId: string; appId: string; scopes: string[]; onClose: () => void; onIssued: (token: RuntimeTokenIssuedRow) => void }) {
  const [scope, setScope] = useState(scopes[0] ?? "");
  const [name, setName] = useState("");
  const [days, setDays] = useState("");
  const [networks, setNetworks] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const badDays = days.trim() !== "" && expiryOf(days) === null;

  const submit = () => {
    setError(null);
    start(async () => {
      const r = await issueToken(projectId, appId, { scope, name: name.trim(), expires_in_days: expiryOf(days), allowed_cidrs: networksOf(networks) });

      if (!r.ok) {
        setError(r.error);
        return;
      }

      onIssued(r.data);
    });
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title="New runtime token"
      description="Reads this app's secrets in one scope, read-only."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={pending || !scope || badDays}>{pending ? "Issuing…" : "Issue token"}</Button>
        </>
      }
    >
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (scope && !badDays) submit(); }}>
        <div className="block text-sm">
          <span className="mb-1 block text-xs text-secondary">Scope</span>
          <Select value={scope} options={scopes.map((s) => ({ value: s, label: s }))} onChange={setScope} mono aria-label="Scope" />
        </div>
        <Field label="Name (optional)" hint="Where it is used, for the list.">
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="laptop" autoComplete="off" />
        </Field>
        <Field label="Expires in days (optional)" hint="Empty: the organization's maximum, or 90 days.">
          <Input value={days} onChange={(e) => setDays(e.target.value)} inputMode="numeric" placeholder="30" autoComplete="off" />
        </Field>
        <Field label="Allowed networks (recommended)" hint="CIDRs, one per line; empty reads from anywhere.">
          <Textarea value={networks} onChange={(e) => setNetworks(e.target.value)} placeholder="10.0.0.0/8" spellCheck={false} className="font-mono" />
        </Field>
        {badDays && <p role="alert" className="text-sm text-status-bad">Expiry is a whole number of days.</p>}
        {error && <p role="alert" className="text-sm text-status-bad">{error}</p>}
      </form>
    </Dialog>
  );
}
