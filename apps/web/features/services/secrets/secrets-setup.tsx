"use client";

import { KeyRound } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { setService } from "../actions";
import { ServiceHeader } from "../components/service-header";
import { ServiceLayout } from "../components/service-layout";
import { ServiceStatusBadge } from "../components/service-status-badge";

const STEPS = [
  "Each secret has a name and is applied to the scopes you pick; the platform keeps only the names, versions and per-scope state.",
  "The value is written straight to the organization's secrets backend and never shown again.",
  "A deployed app reads its scope's secrets at runtime through the platform, with a read-only runtime token.",
];

const REQUIREMENTS = [
  "A secrets backend connected for the organization (Connect › Secrets).",
  "At least one scope on the app.",
  "app.configure to enable it; secrets.write to create secrets.",
];

export function SecretsSetup({ projectId, projectName, appId, appName, canConfigure }: { projectId: string; projectName: string; appId: string; appName: string; canConfigure: boolean }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const base = `/projects/${projectId}/apps/${appId}`;

  const enable = () => {
    setError(null);
    start(async () => {
      const r = await setService(projectId, appId, "secrets", true);

      if (!r.ok) {
        setError(r.error);
        return;
      }

      router.replace(`${base}/services/secrets?notice=enabled`);
      router.refresh();
    });
  };

  return (
    <ServiceLayout>
      <ServiceHeader
        crumbs={[{ label: "Projects", href: "/projects" }, { label: projectName, href: `/projects/${projectId}` }, { label: appName, href: base }, { label: "Services", href: `${base}/services` }, { label: "Secrets" }]}
        icon={KeyRound}
        title="Secrets"
        badge={<ServiceStatusBadge status="disabled" />}
        description={`Secrets is not enabled for ${appName}.`}
        actions={<Button loading={pending} disabled={!canConfigure} onClick={enable}>Enable Secrets</Button>}
      />
      {!canConfigure && <p role="status" className="text-sm text-secondary">Only someone with app.configure can enable Secrets.</p>}
      {error && <p role="alert" className="rounded-lg border border-status-bad/30 bg-status-bad/10 px-3 py-2 text-sm text-status-bad">{error}</p>}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel>
          <PanelHeader title="How it works" />
          <PanelBody><ol className="list-decimal space-y-2 pl-5 text-sm text-secondary">{STEPS.map((s) => <li key={s}>{s}</li>)}</ol></PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Requirements" />
          <PanelBody><ul className="list-disc space-y-2 pl-5 text-sm text-secondary">{REQUIREMENTS.map((s) => <li key={s}>{s}</li>)}</ul></PanelBody>
        </Panel>
      </div>
    </ServiceLayout>
  );
}
