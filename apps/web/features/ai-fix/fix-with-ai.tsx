"use client";

import { ExternalLink, Loader2, Sparkles, Square } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { LiveLog } from "@/features/jobs";
import { call } from "@/lib/call";
import { aiFixRun, cancelAiFix, startAiFix } from "./actions";
import type { AiFixKind, AiFixRunRow as AiFixRun } from "@/lib/v1";

const POLL_MS = 2000;
export const ENDED = ["pr_opened", "no_pr", "failed", "cancelled"];

const DESCRIPTION: Record<AiFixKind, string> = {
  security_fix_ai: "The organization's AI agent works on the vulnerabilities the dependency bump cannot fix, in a sandbox on the platform's worker. The platform runs the app's tests on its changes and opens a pull request only when they pass. It never merges or deploys.",
  ci_fix_ai: "The organization's AI agent works on this failed run from its log, in a sandbox on the platform's worker. The platform runs the app's tests on its changes and opens a pull request only when they pass. It never merges or deploys.",
};

type Props = {
  projectId: string;
  appId: string;
  kind: AiFixKind;
  run?: number;
  job?: string;
  appName?: string;
  size?: "sm" | "md";
};

export function FixWithAiButton({ projectId, appId, kind, run, job, appName, size }: Props) {
  const [open, setOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [state, setState] = useState<AiFixRun | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;
    let alive = true;
    const tick = async () => {
      const r = await call(() => aiFixRun(projectId, appId, jobId), (e) => ({ ok: false as const, error: e }));
      if (!alive) return;
      if (!r.ok) { setError(r.error); return; }
      setState(r.data);
      if (ENDED.includes(r.data.status)) alive = false;
    };
    tick();
    const timer = setInterval(() => { if (alive) tick(); }, POLL_MS);
    return () => { alive = false; clearInterval(timer); };
  }, [jobId, projectId, appId]);

  const start = async () => {
    setOpen(true);
    setStarting(true);
    setError(null);
    setState(null);
    setJobId(null);
    const r = await call(() => startAiFix(projectId, appId, kind, run, job), (e) => ({ ok: false as const, error: e }));
    setStarting(false);
    if (!r.ok) { setError(r.error); return; }
    setJobId(r.data);
  };

  const cancel = async () => {
    if (!jobId) return;
    const r = await call(() => cancelAiFix(projectId, appId, jobId), (e) => ({ ok: false as const, error: e }));
    if (!r.ok) setError(r.error);
    else setState(r.data);
  };

  const running = !!jobId && !(state && ENDED.includes(state.status));
  const pr = state?.pull_request;
  const detail = jobId ? `/projects/${projectId}/apps/${appId}/ai-fix/${jobId}` : null;

  return (
    <>
      <Button variant="outline" size={size} onClick={start} disabled={starting || running} aria-busy={starting || running || undefined}>
        <Sparkles className="size-4" strokeWidth={1.75} aria-hidden />
        Fix with AI{appName && <span className="font-normal opacity-70"> · {appName}</span>}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Fix with AI"
        description={DESCRIPTION[kind]}
        className="max-w-3xl"
        footer={
          <>
            {running && !state?.cancel_requested && (
              <Button variant="ghost" onClick={cancel}>
                <Square className="size-3.5" aria-hidden />
                Stop
              </Button>
            )}
            <Button variant="ghost" onClick={() => setOpen(false)}>Close</Button>
            {detail && state && ENDED.includes(state.status) && <Link href={detail} className={buttonVariants({ variant: "outline" })}>Transcript</Link>}
            {pr && (
              <a href={pr.url} target="_blank" rel="noreferrer" className={buttonVariants({ variant: "default" })}>
                Review PR #{pr.number}
                <ExternalLink className="size-3.5" aria-hidden />
              </a>
            )}
          </>
        }
      >
        <div className="flex flex-col gap-3 text-sm">
          {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{error}</div>}
          {starting && <span role="status" className="inline-flex items-center gap-2 text-secondary"><Loader2 className="size-4 animate-spin" aria-hidden />Starting the agent…</span>}
          {state?.cancel_requested && running && <p role="status">Stopping before the model&apos;s next turn…</p>}
          {pr && <p role="status">Pull request #{pr.number} is open. It goes through CI and review like any other change.</p>}
          {state && (state.status === "no_pr" || state.status === "failed" || state.status === "cancelled") && (
            <div role="alert" className="rounded-md border border-foreground px-3 py-2">{state.reason || "The run ended without a pull request. The log says why."}</div>
          )}
          {state?.summary && ENDED.includes(state.status) && (
            <div className="flex flex-col gap-1">
              <span className="text-xs text-secondary">The agent&apos;s summary</span>
              <p className="whitespace-pre-wrap">{state.summary}</p>
            </div>
          )}
          {state?.tests && <pre className="max-h-48 overflow-auto rounded-md border px-3 py-2 font-mono text-xs">{state.tests}</pre>}
          {jobId && <LiveLog jobId={jobId} live={running} title="Agent log" />}
        </div>
      </Dialog>
    </>
  );
}
