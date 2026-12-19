"use client";

import { KeyRound, MoreHorizontal, Plus } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { Menu, type MenuItem } from "@/components/ui/menu";
import { cn } from "@/lib/utils";
import { ServiceHeader } from "../components/service-header";
import { ServiceLayout } from "../components/service-layout";
import { ServiceStatusBadge } from "../components/service-status-badge";
import { activeTab, ServiceTabs, type ServiceTab } from "../components/service-tabs";

export type SecretsAccess = { write: boolean; token: boolean; audit: boolean; backend: boolean; hasScopes: boolean };

export function secretsTabs(root: string, count: number | undefined, audit: boolean): ServiceTab[] {
  return [
    { id: "secrets", label: "Secrets", href: root, count },
    { id: "runtime-tokens", label: "Runtime tokens", href: `${root}/runtime-tokens` },
    ...(audit ? [{ id: "access-log", label: "Access log", href: `${root}/access-log` }] : []),
    { id: "settings", label: "Settings", href: `${root}/settings` },
  ];
}

export function SecretsLayout({ projectId, projectName, appId, appName, count, access, children }: { projectId: string; projectName: string; appId: string; appName: string; count?: number; access: SecretsAccess; children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const base = `/projects/${projectId}/apps/${appId}`;
  const root = `${base}/services/secrets`;
  const tabs = secretsTabs(root, count, access.audit);
  const active = activeTab(tabs, pathname);
  const primary = cn(buttonVariants({ size: "md" }));

  const menu: (MenuItem | "separator")[] = [
    { label: "Secrets settings", onSelect: () => router.push(`${root}/settings`) },
    ...(access.audit ? [{ label: "Access log", onSelect: () => router.push(`${root}/access-log`) }] : []),
    ...(access.backend ? [{ label: "Backend connection", onSelect: () => router.push("/connect/secrets") }] : []),
  ];

  return (
    <ServiceLayout>
      <ServiceHeader
        crumbs={[{ label: "Projects", href: "/projects" }, { label: projectName, href: `/projects/${projectId}` }, { label: appName, href: base }, { label: "Services", href: `${base}/services` }, { label: "Secrets" }]}
        icon={KeyRound}
        title="Secrets"
        badge={<ServiceStatusBadge status="enabled" />}
        description={`Manage secrets for ${appName} across scopes.`}
        actions={
          <>
            {active === "secrets" && access.write && <Link href={`${root}/new`} className={primary}><Plus aria-hidden className="size-4" strokeWidth={2} /> New secret</Link>}
            {active === "runtime-tokens" && access.token && (access.hasScopes ? (
              <Link href={`${root}/runtime-tokens?new=1`} className={primary}><Plus aria-hidden className="size-4" strokeWidth={2} /> New token</Link>
            ) : (
              <button type="button" disabled title="Create a scope first: a token is issued for one scope." className={primary}><Plus aria-hidden className="size-4" strokeWidth={2} /> New token</button>
            ))}
            {menu.length > 0 && (
              <Menu
                label="More actions"
                items={menu}
                trigger={({ open, toggle, id }) => (
                  <button type="button" aria-label="More actions" title="More actions" aria-haspopup="menu" aria-expanded={open} aria-controls={id} onClick={toggle} className="flex size-9 items-center justify-center rounded-md border border-border text-secondary transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
                    <MoreHorizontal aria-hidden className="size-[18px]" strokeWidth={1.75} />
                  </button>
                )}
              />
            )}
          </>
        }
      />
      <ServiceTabs label="Secrets" tabs={tabs}>{children}</ServiceTabs>
    </ServiceLayout>
  );
}
