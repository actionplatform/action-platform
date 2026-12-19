"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { setService } from "../actions";
import { ServiceStatusBadge } from "../components/service-status-badge";
import { pluralize } from "../model";

export type SecretsSettingsProps = { projectId: string; appId: string; canConfigure: boolean; canBackend: boolean; secrets?: number; scopes?: number };

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[12rem_minmax(0,1fr)] sm:gap-4">
      <dt className="text-secondary">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

export function SecretsSettings({ projectId, appId, canConfigure, canBackend, secrets, scopes }: SecretsSettingsProps) {
  const router = useRouter();
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const holds = secrets !== undefined && secrets > 0;
  const base = `/projects/${projectId}/apps/${appId}`;

  const disable = () =>
    start(async () => {
      const r = await setService(projectId, appId, "secrets", false);

      if (!r.ok) {
        setError(r.error);
        return;
      }

      setConfirm(false);
      router.replace(`${base}/services?notice=disabled`);
      router.refresh();
    });

  return (
    <div className="space-y-6">
      <Panel>
        <PanelHeader title="General" />
        <PanelBody>
          <dl className="space-y-3 text-sm">
            <Row label="Name">Secrets</Row>
            <Row label="Status"><ServiceStatusBadge status="enabled" /></Row>
            <Row label="How it works">
              <span className="text-secondary">Each secret has a name and is applied to the scopes you pick. The value goes straight to the organization&apos;s secrets backend and is never shown again; the platform keeps the name, version and per-scope state.{secrets !== undefined ? ` This app keeps ${pluralize(secrets, "secret", "secrets")} in ${pluralize(scopes ?? 0, "scope", "scopes")}.` : ""}</span>
            </Row>
          </dl>
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader title="Configuration" />
        <PanelBody>
          <dl className="space-y-3 text-sm">
            <Row label="Backend">
              <span className="text-secondary">Values live in the organization&apos;s default secrets connection. </span>
              {canBackend ? <Link href="/connect/secrets" className="underline underline-offset-4 hover:text-foreground">Manage the backend connection</Link> : <span className="text-secondary">Someone with connect.manage connects and checks it.</span>}
            </Row>
            <Row label="Per-scope application"><span className="text-secondary">A write is applied to each scope on its own and shows as applied, pending or failed. A failed or pending scope is applied again from the secret&apos;s menu.</span></Row>
            <Row label="platform.toml"><span className="text-secondary">Enabling records the service under <code className="font-mono text-[13px] text-foreground">[services]</code> as <code className="font-mono text-[13px] text-foreground">secrets = &quot;platform&quot;</code>.</span></Row>
          </dl>
        </PanelBody>
      </Panel>

      {canConfigure && (
        <Panel className="border-status-bad/30">
          <PanelHeader title="Danger zone" />
          <PanelBody className="space-y-3 text-sm">
            <p className="text-secondary">Disabling Secrets stops runtime reads for this app, stops handing deploys a runtime token and blocks creating or changing secrets. Nothing is deleted for you: the platform refuses to disable the service while the app still keeps secrets.</p>
            {holds && <p role="status" className="text-status-warn">This app still keeps {pluralize(secrets, "secret", "secrets")}. Delete them before disabling Secrets.</p>}
            <Button variant="destructive" disabled={holds} onClick={() => { setError(null); setConfirm(true); }}>Disable Secrets</Button>
          </PanelBody>
        </Panel>
      )}

      <ConfirmDialog
        open={confirm}
        onClose={() => { if (!pending) setConfirm(false); }}
        title="Disable Secrets?"
        description="Runtime reads and new deploy tokens stop for this app until Secrets is enabled again. The service is removed from the catalog's Enabled list."
        confirmLabel="Disable Secrets"
        danger
        pending={pending}
        onConfirm={disable}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </ConfirmDialog>
    </div>
  );
}
