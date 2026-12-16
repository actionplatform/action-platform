import { headers } from "next/headers";
import { publicOrigin } from "@/lib/origin";
import { redirect } from "next/navigation";
import { githubInstallations } from "@/lib/github-installations";
import { oauthApps } from "@/lib/oauth";
import { getSession } from "@/lib/session";
import { setupStatus } from "@/lib/setup";
import { SetupWizard } from "./wizard";

type Search = { org?: string; connected?: string; oauth_error?: string; github_app?: string; step?: string; setup_action?: string };

export const dynamic = "force-dynamic";

export default async function SetupPage({ searchParams }: { searchParams: Promise<Search> }) {
  const status = await setupStatus();
  const query = await searchParams;
  const session = status.hasUser ? await getSession() : null;
  if (status.hasUser && !session) redirect("/login");
  if (status.complete && !query.org) redirect("/projects");

  const h = await headers();
  const origin = publicOrigin(h);

  const initialStep = !status.dbOk ? 1 : !status.hasUser ? 2 : status.hasOrg ? 4 : 3;
  const none = { configured: false, slug: null as string | null };
  const apps = session && status.hasOrg && session.grants["connect.manage"] ? await oauthApps() : { github: none, gitlab: none, bitbucket: none };
  const github = "has_app_key" in apps.github ? apps.github : null;
  const githubSetup = github?.configured && github.has_app_key && github.slug
    ? { app: { slug: github.slug, ownerAvatar: github.owner_avatar, htmlUrl: github.html_url, installNewUrl: github.install_new_url }, installations: await githubInstallations(), setupAction: query.setup_action ?? null }
    : null;

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <SetupWizard
        initialStep={initialStep}
        dbError={status.error}
        initialOrgId={query.org ?? null}
        oauth={{ configured: { github: apps.github.configured, gitlab: apps.gitlab.configured, bitbucket: apps.bitbucket.configured }, origin, connected: query.connected ?? null, error: query.oauth_error ?? null, githubApp: apps.github.slug ?? null, githubSetup }}
      />
    </div>
  );
}
