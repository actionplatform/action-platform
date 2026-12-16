import { Download } from "lucide-react";
import { headers } from "next/headers";
import Link from "next/link";
import { PluginSection } from "@/components/layout/plugin-section";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { githubInstallations } from "@/lib/github-installations";
import { hostAccess } from "@/lib/host-access";
import { oauthApps } from "@/lib/oauth";
import { publicOrigin } from "@/lib/origin";
import { requireOrg } from "@/lib/session";
import { hostsOf } from "@/lib/source-hosts";
import { ConnectHosts, GitHubAppSetup, SourceHosts } from "@/features/integrations";

export const dynamic = "force-dynamic";

type Query = { connected?: string; oauth_error?: string; github_app?: string; step?: string; setup_action?: string; org?: string };

export default async function GitPage({ searchParams }: { searchParams: Promise<Query> }) {
  const { session, org } = await requireOrg();
  const query = await searchParams;
  const canManage = !!session.grants["connect.manage"];
  const [hosts, apps] = await Promise.all([hostsOf(org.id), canManage ? oauthApps() : null]);
  const access = Object.fromEntries(await Promise.all(hosts.filter((h) => canManage && h.kind !== "generic").map(async (h) => [h.id, await hostAccess(org.id, h.id)] as const)));
  const origin = publicOrigin(await headers());
  const github = apps?.github;
  const appKey = !!github?.configured && !!github.has_app_key && !!github.slug;
  const deleted = !!query.oauth_error?.includes("GitHub App was deleted on GitHub");
  const installations = appKey ? await githubInstallations() : { ok: true as const, installations: [] };
  const setup = appKey && github?.slug ? { slug: github.slug, ownerAvatar: github.owner_avatar, htmlUrl: github.html_url, installNewUrl: github.install_new_url } : null;
  const installedEverywhere = installations.ok && installations.installations.length > 0 && installations.installations.every((i) => i.status === "installed_all" || i.status === "installed_selected");
  const showSetup = canManage && (deleted || appKey) && (deleted || !installedEverywhere || !!query.step || !!query.setup_action);
  const connected = { github: [] as string[], gitlab: [] as string[], bitbucket: [] as string[] };
  for (const host of hosts) if (host.authKind === "oauth" && host.login && host.kind in connected) connected[host.kind as keyof typeof connected].push(host.login);

  return (
    <>
      <p className="mb-5 text-sm text-secondary">Where the code lives: the GitHub, GitLab and Bitbucket accounts the organization clones, pushes and releases with.</p>
      <div className="space-y-5">
        <Panel>
          <PanelHeader title="Connect" description="Sign an account in, or install the GitHub App on another organization." />
          <div className="space-y-3 p-4">
            {query.connected && <div className="text-sm text-secondary">Connected {query.connected}.</div>}
            {showSetup && <GitHubAppSetup app={setup} installations={installations} expectedOrg={query.org ?? null} error={deleted ? null : query.oauth_error ?? null} deleted={deleted} setupAction={query.setup_action ?? null} orgId={org.id} returnTo="/connect/git" />}
            {apps ? (
              <ConnectHosts
                configured={{ github: apps.github.configured, gitlab: apps.gitlab.configured, bitbucket: apps.bitbucket.configured }}
                connected={connected}
                origin={origin}
                orgId={org.id}
                returnTo="/connect/git"
                githubApp={apps.github.slug ?? null}
                githubAppKey={!apps.github.configured || !!apps.github.has_app_key}
                error={query.oauth_error ?? null}
              />
            ) : (
              <p className="text-sm text-secondary">Owners and admins connect the organization&apos;s code hosts and set up its OAuth apps.</p>
            )}
          </div>
        </Panel>
        <SourceHosts hosts={hosts} access={access} canManage={canManage} />
        {canManage && connected.github.length > 0 && (
          <Link href="/import" className="flex items-center gap-3 rounded-lg border border-border px-4 py-3 text-sm transition-colors hover:border-border-hover hover:bg-surface-hover">
            <Download className="size-4 text-secondary" strokeWidth={1.75} />
            <span><span className="font-medium">Import from GitHub</span> <span className="text-secondary">— bring the repositories, teams, people and projects in.</span></span>
          </Link>
        )}
        <PluginSection groups={["access", "other"]} title="Other plugins" description="Installed plugins that belong to no other Connect page." />
      </div>
    </>
  );
}
