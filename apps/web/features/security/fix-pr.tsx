"use client";

import { ExternalLink, GitPullRequest, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FixWithAiButton } from "@/features/ai-fix";
import { LiveLog } from "@/features/jobs";
import { call } from "@/lib/call";
import { fixJob, openFixPr } from "./actions";
import type { FixJob, FixPr } from "./types";

const POLL_MS = 2000;
const FINISHED = ["done", "failed"];

type Props = { projectId: string; appId: string; appName?: string; aiFix?: boolean };

export function FixPrButton({ projectId, appId, appName, aiFix = false }: Props) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<FixJob | null>(null);
  const [pr, setPr] = useState<FixPr | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;
    let alive = true;
    const tick = async () => {
      const r = await call(() => fixJob(projectId, jobId), (e) => ({ ok: false as const, error: e }));
      if (!alive) return;
      if (!r.ok) { setError(r.error); return; }
      setJob(r.data);
      if (r.data.pull_request) setPr(r.data.pull_request);
      if (FINISHED.includes(r.data.status)) {
        alive = false;
        router.refresh();
      }
    };
    tick();
    const timer = setInterval(() => { if (alive) tick(); }, POLL_MS);
    return () => { alive = false; clearInterval(timer); };
  }, [jobId, projectId, router]);

  const start = async () => {
    setOpen(true);
    setStarting(true);
    setError(null);
    setJob(null);
    setPr(null);
    setJobId(null);
    const r = await call(() => openFixPr(projectId, appId), (e) => ({ ok: false as const, error: e }));
    setStarting(false);
    if (!r.ok) { setError(r.error); return; }
    if (r.data.pull_request) setPr(r.data.pull_request);
    else setJobId(r.data.job_id ?? null);
  };

  const running = !!jobId && !(job && FINISHED.includes(job.status));
  const failed = job?.status === "failed";

  return (
    <>
      <Button onClick={start} disabled={starting || running} aria-busy={starting || running || undefined}>
        <GitPullRequest className="size-4" strokeWidth={1.75} aria-hidden />
        Open fix PR{appName && <span className="font-normal opacity-70"> · {appName}</span>}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Fix pull request"
        description="The platform bumps the vulnerable dependencies of the default branch to their fixed versions, regenerates the lockfiles and opens the pull request on the app's code host."
        className="max-w-3xl"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>Close</Button>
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
          {starting && <span role="status" className="inline-flex items-center gap-2 text-secondary"><Loader2 className="size-4 animate-spin" aria-hidden />Queuing the fix…</span>}
          {pr && !jobId && <p role="status">A fix pull request is already open for this app: #{pr.number}.</p>}
          {pr && jobId && <p role="status">Pull request #{pr.number} is open.</p>}
          {job?.skipped && <p role="status">Nothing to open: {job.skipped}.</p>}
          {failed && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{job?.error || "The fix job failed. The log says why."}</div>}
          {job && job.left.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-xs text-secondary">Not fixed by this pull request</span>
              <ul className="flex flex-col gap-0.5 text-[13px]">
                {job.left.map((l) => <li key={`${l.lockfile}:${l.package}`}><span className="font-mono">{l.package}</span> <span className="text-secondary">({l.lockfile})</span>: {l.reason}</li>)}
              </ul>
              {aiFix && FINISHED.includes(job.status) && <div><FixWithAiButton projectId={projectId} appId={appId} kind="security_fix_ai" size="sm" /></div>}
            </div>
          )}
          {jobId && <LiveLog jobId={jobId} live={running} title="Fix job log" />}
        </div>
      </Dialog>
    </>
  );
}
