"use client";

import { ExternalLink, Rocket, Tag } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { AiUnavailable } from "@/features/ai";
import { FixWithAiButton } from "@/features/ai-fix";
import { cn } from "@/lib/utils";
import { AcceptRiskDialog } from "./accept-risk-dialog";
import { FixPromptButton } from "./fix-prompt";
import { FixPrButton } from "./fix-pr";
import { longDate, nextStep, refLabel, statusLabel, versionLabel } from "./format";
import { SeverityBadge } from "./severity-badge";
import type { Finding } from "./types";

function Label({ children }: { children: string }) {
  return <h3 className="text-xs uppercase tracking-wide text-secondary">{children}</h3>;
}

export function RiskAcceptedTag({ until, className }: { until?: string | null; className?: string }) {
  return <span className={cn("text-xs text-muted-foreground", className)}>Risk accepted{until ? ` until ${longDate(until)}` : ""}</span>;
}

export function DetailPanel({ projectId, finding, canAccept, canOpenPr = false, aiFix = false, aiFixUnavailable }: { projectId: string; finding: Finding; canAccept: boolean; canOpenPr?: boolean; aiFix?: boolean; aiFixUnavailable?: string }) {
  const [accepting, setAccepting] = useState(false);
  const live = finding.apps.filter((a) => (a.status ?? "open") === "open");
  const prs = live.filter((a) => a.fix_pr);
  const open = canOpenPr && finding.fixed_in && !finding.accepted_risk ? live.filter((a) => !a.fix_pr && a.refs.some((r) => r.kind === "branch")) : [];
  const branched = live.filter((a) => a.refs.some((r) => r.kind === "branch"));
  const fixable = canOpenPr && !finding.accepted_risk ? branched : [];
  const agent = aiFix ? fixable : [];
  const blocked = !canOpenPr || live.length === 0 ? null
    : finding.accepted_risk ? "Fix with AI: the risk is accepted, so there is nothing to fix."
    : branched.length === 0 ? "Fix with AI: the finding sits in a scope only; it needs a branch of the app to commit on."
    : null;
  const aiOff = canOpenPr && !finding.accepted_risk && branched.length > 0 && !aiFix && aiFixUnavailable ? `Fix with AI: ${aiFixUnavailable}` : null;
  const merged = finding.apps.filter((a) => a.status === "fix_merged");
  const released = finding.apps.filter((a) => a.status === "released");
  const steps = [...merged, ...released];
  const named = finding.apps.length > 1;
  const paths = finding.apps.filter((a) => a.path.length > 0);
  const cvss = finding.cvss == null ? "CVSS —" : `CVSS ${finding.cvss.toFixed(1)}`;

  return (
    <aside aria-label="Vulnerability detail" className="flex min-w-0 flex-col gap-4 rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={finding.severity} />
          {finding.accepted_risk && <RiskAcceptedTag until={finding.accepted_risk.until} />}
          {finding.status && finding.status !== "open" && <span className="text-xs text-secondary">{statusLabel(finding)}</span>}
        </div>
        <h2 className="text-lg font-semibold leading-6">{finding.package} <span className="font-normal text-secondary">{versionLabel(finding)}</span></h2>
        <span className="break-all font-mono text-xs text-secondary">{finding.id} · {cvss}</span>
      </div>

      <p className="text-sm text-foreground/90">{finding.summary}</p>

      <section className="flex flex-col gap-2">
        <Label>Where it is</Label>
        <ul className="flex flex-col gap-1.5">
          {finding.apps.map((a) => (
            <li key={a.app_id} className="flex flex-wrap justify-between gap-x-3 gap-y-0.5 rounded-md border border-border bg-background px-2.5 py-2 text-sm">
              <span className="font-medium">{a.name}</span>
              <span className="font-mono text-xs text-secondary">{refLabel(a)}</span>
            </li>
          ))}
        </ul>
      </section>

      {paths.length > 0 && (
        <section className="flex flex-col gap-1.5">
          <Label>Dependency path</Label>
          {paths.map((a) => (
            <code key={a.app_id} className="whitespace-pre-wrap break-words rounded-md border border-border bg-background px-2.5 py-2 font-mono text-xs text-foreground/90">
              {paths.length > 1 && <span className="mb-1 block text-secondary">{a.name}</span>}
              {a.path.join("\n└─ ")}
            </code>
          ))}
        </section>
      )}

      <section className="flex flex-col gap-1.5">
        <Label>Fix</Label>
        {finding.status === "fixed" ? (
          <p className="text-sm text-foreground/90">{finding.scope === "dev" ? "Fixed on the default branch. A dev dependency ships in no release, so no deploy was needed." : "Fixed in every scope that ran a vulnerable version."}</p>
        ) : steps.length > 0 && live.length === 0 ? (
          steps.map((a) => <p key={a.app_id} className="text-sm text-foreground/90">{named && <span className="font-medium">{a.name}: </span>}{nextStep(a)}</p>)
        ) : (
          <p className="text-sm text-foreground/90">{finding.fixed_in ? <>Upgrade to <span className="font-mono">{finding.fixed_in}</span>.</> : "No compatible fix"}</p>
        )}
      </section>

      <div className="flex flex-wrap gap-2">
        {prs.map((a) => (
          <a key={a.app_id} href={a.fix_pr!.url} target="_blank" rel="noreferrer" className={buttonVariants({ variant: "default" })}>
            Review PR #{a.fix_pr!.number}{prs.length > 1 && <span className="font-normal opacity-70"> · {a.name}</span>}
            <ExternalLink className="size-3.5" aria-hidden />
          </a>
        ))}
        {merged.map((a) => (
          <Link key={a.app_id} href={`/projects/${projectId}/apps/${a.app_id}/releases/new`} className={buttonVariants({ variant: "default" })}>
            <Tag className="size-4" strokeWidth={1.75} aria-hidden />
            Fix merged · release it{named && <span className="font-normal opacity-70"> · {a.name}</span>}
          </Link>
        ))}
        {released.map((a) => (
          <Link key={a.app_id} href={`/projects/${projectId}/apps/${a.app_id}/deployments/new`} className={buttonVariants({ variant: "default" })}>
            <Rocket className="size-4" strokeWidth={1.75} aria-hidden />
            Released · deploy to {a.deploy_to?.[0] ?? "a scope"}{named && <span className="font-normal opacity-70"> · {a.name}</span>}
          </Link>
        ))}
        {open.map((a) => (
          <FixPrButton key={a.app_id} projectId={projectId} appId={a.app_id} appName={open.length > 1 || prs.length > 0 ? a.name : undefined} aiFix={aiFix} />
        ))}
        {agent.map((a) => (
          <FixWithAiButton key={a.app_id} projectId={projectId} appId={a.app_id} kind="security_fix_ai" pullRequest={a.fix_pr?.number} appName={agent.length > 1 ? a.name : undefined} />
        ))}
        {blocked && <p role="note" className="text-[13px] text-secondary">{blocked}</p>}
        {aiOff && <AiUnavailable reason={aiOff} />}
        {finding.status !== "fixed" && <FixPromptButton projectId={projectId} filter="all" vuln={finding.id} />}
        {canAccept && !finding.accepted_risk && <Button variant="outline" onClick={() => setAccepting(true)}>Accept risk…</Button>}
      </div>

      {canAccept && <AcceptRiskDialog projectId={projectId} finding={finding} open={accepting} onClose={() => setAccepting(false)} />}
    </aside>
  );
}
