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
import { AiFixTimeline, ENDED } from "./timeline";

const POLL_MS = 2000;
const WAITING_POLL_MS = 15000;
const LIVE = ["queued", "running"];

type Mode = "ci" | "sandbox";

const WHAT: Record<AiFixKind, string> = {
  security_fix_ai: "the vulnerabilities the dependency bump cannot fix",
  ci_fix_ai: "this failed run, from its log",
};

function description(kind: AiFixKind, mode: Mode | null, pullRequest?: number): string {
  if (pullRequest) return `The organization's AI agent works on what pull request #${pullRequest} leaves of ${WHAT[kind]}, reading and writing the app's files through the code host on that pull request's branch; nothing runs on the platform. No issue, branch or pull request is opened: it commits on the pull request, the app's CI tests it, and when CI fails the agent tries again, 3 attempts in all. It never merges or deploys.`;
  if (mode === "sandbox") return `The organization's AI agent works on ${WHAT[kind]}, in a sandbox on the platform's worker. The platform runs the app's tests on its changes and opens a pull request only when they pass. It never merges or deploys.`;
  if (mode === "ci") return `The organization's AI agent works on ${WHAT[kind]}, reading and writing the app's files through the code host; nothing runs on the platform. The platform opens an issue and a draft pull request, the app's CI tests it, and it is marked ready for review once CI is green. When CI fails the agent tries again, 3 attempts in all. It never merges or deploys.`;
  return `The organization's AI agent works on ${WHAT[kind]}. It never merges or deploys.`;
}

type Props = {
  projectId: string;
  appId: string;
  kind: AiFixKind;
  run?: number;
  job?: string;
  pullRequest?: number;
  appName?: string;
  size?: "sm" | "md";
};

export function FixWithAiButton({ projectId, appId, kind, run, job, pullRequest, appName, size }: Props) {
  const [open, setOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode | null>(null);
  const [stopping, setStopping] = useState(false);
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
      if (ENDED.includes(r.data.status)) { alive = false; return; }
      timer = setTimeout(tick, r.data.status === "waiting_ci" ? WAITING_POLL_MS : POLL_MS);
    };
    let timer = setTimeout(tick, 0);
    return () => { alive = false; clearTimeout(timer); };
  }, [jobId, projectId, appId]);

  const start = async () => {
    setOpen(true);
    setStarting(true);
    setError(null);
    setState(null);
    setJobId(null);
    setMode(null);
    setStopping(false);
    const r = await call(() => startAiFix(projectId, appId, kind, run, job, pullRequest), (e) => ({ ok: false as const, error: e }));
    setStarting(false);
    if (!r.ok) { setError(r.error); return; }
    setMode(r.data.mode ?? null);
    setJobId(r.data.job_id);
  };

  const cancel = async () => {
    if (!jobId) return;
    const r = await call(() => cancelAiFix(projectId, appId, jobId), (e) => ({ ok: false as const, error: e }));
    if (!r.ok) { setError(r.error); return; }
    setState(r.data);
    setStopping(true);
  };

  const running = !!jobId && !(state && ENDED.includes(state.status));
  const pr = state?.pull_request;
  const shownMode = (state?.mode as Mode | undefined) ?? mode;
  const live = !state || LIVE.includes(state.status);
  const detail = jobId ? `/projects/${projectId}/apps/${appId}/ai-fix/${jobId}` : null;

  return (
    <>
      <Button variant="outline" size={size} onClick={start} disabled={starting || running} aria-busy={starting || running || undefined}>
        <Sparkles className="size-4" strokeWidth={1.75} aria-hidden />
        Fix with AI{pullRequest ? ` on PR #${pullRequest}` : ""}{appName && <span className="font-normal opacity-70"> · {appName}</span>}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Fix with AI"
        description={description(kind, shownMode, pullRequest)}
        className="max-w-3xl"
        footer={
          <>
            {running && !stopping && !state?.cancel_requested && (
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
          {(stopping || state?.cancel_requested) && running && <p role="status">Stopping before the model&apos;s next turn…</p>}
          {state && <AiFixTimeline run={state} />}
          {pr && state?.status === "pr_opened" && <p role="status">Pull request #{pr.number} is open. It goes through CI and review like any other change.</p>}
          {pr && state?.status === "waiting_ci" && <p role="status">Draft pull request #{pr.number} is open and the app&apos;s CI runs on it. Nothing holds a worker meanwhile; you can close this and come back.</p>}
          {pr && state?.status === "ready" && <p role="status">CI is green: pull request #{pr.number} is ready for review. Nothing merges it but a person.</p>}
          {state?.status === "unverified" && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{state.reason || "Not tested: no CI reported on the draft pull request."} It stays a draft.</div>}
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
          {jobId && <LiveLog jobId={jobId} live={running && live} title="Agent log" />}
        </div>
      </Dialog>
    </>
  );
}
