"use client";

import { Check, ExternalLink, RefreshCw, TriangleAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { Owner } from "@/lib/host-access";
import type { Installations } from "@/lib/github-installations";
import { cn } from "@/lib/utils";
import { CreateGitHubAppDialog } from "./connect-hosts";
import { missingPermissions, pollDelay, type SetupStep, setupState } from "./github-app-steps";
import { Account, AccountAvatar, StatusBadge } from "./installation";
import { githubInstallationsVersion } from "./oauth-actions";

export type GitHubAppInfo = { slug: string; ownerAvatar?: string | null; htmlUrl?: string | null; installNewUrl?: string | null };

type Props = {
  app: GitHubAppInfo | null;
  installations: Installations;
  expectedOrg?: string | null;
  error?: string | null;
  deleted?: boolean;
  setupAction?: string | null;
  orgId?: string;
  returnTo: string;
};

const LABELS: Record<SetupStep, string> = { 1: "Create app", 2: "Install on organization(s)", 3: "Accept permissions", 4: "Verify" };

const LINK = "inline-flex h-9 items-center justify-center gap-2 rounded-md px-4 text-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground";
const PRIMARY = cn(LINK, "bg-primary font-medium text-primary-foreground hover:bg-primary-hover");
const SECONDARY = cn(LINK, "border border-border text-foreground hover:bg-surface-hover");

function External({ href, label, primary = false }: { href: string; label: string; primary?: boolean }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" aria-label={`${label} (opens GitHub)`} className={primary ? PRIMARY : SECONDARY}>
      {label} <ExternalLink className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
    </a>
  );
}

export function installNewUrl(app: GitHubAppInfo): string {
  return app.installNewUrl ?? `https://github.com/apps/${app.slug}/installations/new`;
}

export function GitHubAppSetup({ app, installations, expectedOrg, error, deleted = false, setupAction, orgId, returnTo }: Props) {
  const router = useRouter();
  const [creating, setCreating] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const rows = installations.ok ? installations.installations : [];
  const hasApp = app !== null && !deleted;
  const computed = setupState(hasApp, rows);
  const step: SetupStep = installations.ok || !hasApp ? computed.step : 4;
  const complete = installations.ok && computed.complete;
  const installedLogins = computed.installed.map((i) => i.account).join(",");
  const known = useRef<string | null>(null);

  useEffect(() => {
    const now = installedLogins ? installedLogins.split(",") : [];

    if (known.current !== null) {
      const added = now.filter((login) => !known.current!.split(",").includes(login));

      if (added.length > 0) setAnnouncement(added.map((login) => `Installed on ${login}`).join(". "));
    }

    known.current = installedLogins;
  }, [installedLogins]);

  useEffect(() => {
    if (setupAction) router.refresh();
  }, [setupAction, router]);

  useEffect(() => {
    if (!hasApp || complete) return;

    const started = Date.now();
    let version: number | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;

    const tick = async () => {
      if (stopped) return;

      if (document.visibilityState === "visible") {
        const next = await githubInstallationsVersion();

        if (version !== null && next !== null && next !== version) router.refresh();

        if (next !== null) version = next;
      }

      const delay = pollDelay(Date.now() - started);

      if (delay !== null && !stopped) timer = setTimeout(tick, delay);
    };

    const onVisible = () => {
      if (document.visibilityState === "visible") router.refresh();
    };

    timer = setTimeout(tick, 0);
    document.addEventListener("visibilitychange", onVisible);

    return () => {
      stopped = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [hasApp, complete, router]);

  const status = (n: SetupStep): "done" | "current" | "failed" | "todo" => {
    if (n === 1 && deleted) return "failed";

    if (n < step || (n === 4 && complete)) return "done";

    return n === step ? "current" : "todo";
  };

  const body: Record<SetupStep, ReactNode> = {
    1: deleted ? (
      <div className="space-y-2">
        <p>The GitHub App was deleted on GitHub. Create it again to keep connecting repositories.</p>
        <Button size="sm" onClick={() => setCreating(true)}>Create again</Button>
      </div>
    ) : app ? (
      <div className="flex flex-wrap items-center gap-2">
        <AccountAvatar src={app.ownerAvatar} />
        <code className="font-mono text-foreground">{app.slug}</code>
        {app.htmlUrl && <a href={app.htmlUrl} target="_blank" rel="noopener noreferrer" aria-label="View on GitHub (opens GitHub)" className="inline-flex items-center gap-1 text-secondary hover:text-foreground">View on GitHub <ExternalLink className="size-3" strokeWidth={1.75} aria-hidden="true" /></a>}
      </div>
    ) : (
      <div className="space-y-2">
        <p>Create the GitHub App the platform acts as.</p>
        <Button size="sm" onClick={() => setCreating(true)}>Create GitHub App</Button>
      </div>
    ),
    2: (
      <div className="space-y-2">
        <p>Creating the app does not connect it. Install it on each organization whose repositories the platform should manage, and choose All repositories or pick some.</p>
        {hasApp && app && <External href={installNewUrl(app)} label={rows.length > 0 ? "Install on another organization" : "Install on GitHub"} primary={step === 2} />}
        {hasApp && installations.ok && rows.length === 0 && <p className="text-muted-foreground">Not installed anywhere yet.</p>}
        {hasApp && expectedOrg && installations.ok && !rows.some((i) => i.account.toLowerCase() === expectedOrg.toLowerCase()) && rows.length > 0 && (
          <p className="text-muted-foreground"><span className="font-mono text-foreground">{expectedOrg}</span>: not installed.</p>
        )}
      </div>
    ),
    3: (
      <div className="space-y-2">
        {computed.pending.length === 0 && computed.suspended.length === 0 && <p>Every installation has accepted the permissions the platform needs.</p>}
        {computed.pending.map((i) => <Pending key={i.account} installation={i} />)}
        {computed.suspended.map((i) => <Suspended key={i.account} installation={i} />)}
      </div>
    ),
    4: (
      <div className="space-y-2">
        {installations.ok ? (
          rows.length > 0 ? (
            <ul className="space-y-1.5">
              {rows.map((i) => (
                <li key={i.account} className="flex items-center justify-between gap-2 rounded-[6px] border border-border bg-background px-2.5 py-1.5">
                  <Account installation={i} />
                  <StatusBadge status={i.status} />
                </li>
              ))}
            </ul>
          ) : <p className="text-muted-foreground">Not installed anywhere yet.</p>
        ) : (
          <p className="flex items-start gap-2"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" /> Could not read installations: {installations.error}</p>
        )}
        <Button size="sm" variant="outline" onClick={() => router.refresh()}><RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden="true" /> Check again</Button>
      </div>
    ),
  };

  return (
    <section aria-labelledby="github-app-setup" className="rounded-[8px] border border-border p-4">
      <h3 id="github-app-setup" className="text-sm font-semibold">Set up the GitHub App</h3>
      {error && <div role="alert" className="mt-3 rounded-md border border-foreground px-3 py-2 text-[13px]">{error}</div>}
      <ol className="mt-3 space-y-3">
        {([1, 2, 3, 4] as SetupStep[]).map((n) => {
          const s = status(n);

          return (
            <li key={n} aria-current={s === "current" ? "step" : undefined} className="flex gap-3">
              <span className={cn("flex size-6 shrink-0 items-center justify-center rounded-full border text-xs", s === "done" ? "border-foreground bg-foreground text-primary-foreground" : s === "current" ? "border-foreground" : "border-border text-muted-foreground")}>
                {s === "done" ? <Check className="size-3" strokeWidth={3} aria-hidden="true" /> : n}
              </span>
              <div className="min-w-0 flex-1 text-[13px] text-secondary">
                <div className={cn("text-sm", s === "todo" ? "text-muted-foreground" : "font-medium text-foreground")}>
                  {LABELS[n]} <span className="ml-1 text-[12px] font-normal text-muted-foreground">{s === "done" ? "Done" : s === "current" ? "In progress" : s === "failed" ? "Failed" : "Not started"}</span>
                </div>
                {(s === "current" || s === "failed" || n === 4 || (n === 1 && hasApp) || (n === 2 && hasApp && step > 2)) && <div className="mt-1.5">{body[n]}</div>}
              </div>
            </li>
          );
        })}
      </ol>
      <div aria-live="polite" className="sr-only">{announcement}</div>
      {creating && <CreateGitHubAppDialog orgId={orgId} returnTo={returnTo} onClose={() => setCreating(false)} />}
    </section>
  );
}

function Pending({ installation: i }: { installation: Owner }) {
  const missing = missingPermissions(i);

  return (
    <div className="space-y-1.5">
      <p><span className="font-mono text-foreground">{i.account}</span> has not accepted the latest permissions{missing.length ? `: ${missing.join(", ")}` : ""}. An owner of {i.account} must accept them on GitHub.</p>
      {i.configureUrl && <External href={i.configureUrl} label="Review permissions" primary />}
    </div>
  );
}

function Suspended({ installation: i }: { installation: Owner }) {
  return (
    <div className="space-y-1.5">
      <p>Suspended on <span className="font-mono text-foreground">{i.account}</span>. An owner unsuspends it in the installation settings.</p>
      {i.configureUrl && <External href={i.configureUrl} label="Open installation settings" />}
    </div>
  );
}
