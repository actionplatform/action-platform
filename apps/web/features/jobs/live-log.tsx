"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { LogView } from "@/components/ui/log-view";
import { LogBuffer } from "@/lib/log-buffer";
import { usePoll } from "@/lib/use-poll";
import { jobLogs } from "./actions";

const INTERVAL = 3000;

export function useJobLog(jobId: string | null, live: boolean) {
  const buffer = useRef(new LogBuffer());
  const [revision, setRevision] = useState(0);
  const [finished, setFinished] = useState(!live);
  const [status, setStatus] = useState<string>("unknown");
  const [noWorker, setNoWorker] = useState<string | null>(null);
  const [waiting, setWaiting] = useState<string | null>(null);
  const next = useRef(0);
  const id = useRef<string | null>(null);
  const reading = useRef(false);

  useEffect(() => {
    if (id.current !== jobId) {
      id.current = jobId;
      next.current = 0;
      buffer.current.reset();
      setRevision((r) => r + 1);
      setFinished(!live);
    }
  }, [jobId, live]);

  const pull = useCallback(async () => {
    if (!jobId || reading.current) return;
    reading.current = true;
    try {
      const r = await jobLogs(jobId, next.current);
      if (!r.ok || id.current !== jobId) return;
      if (r.data.lines.length > 0) {
        buffer.current.append(r.data.lines.map((l) => ({ seq: l.seq, line: l.line })));
        next.current = r.data.next;
        setRevision((v) => v + 1);
      }
      setStatus(r.data.status);
      setNoWorker(r.data.no_worker ? r.data.kind : null);
      setWaiting(r.data.status === "queued" ? (r.data.waiting ?? null) : null);
      if (r.data.finished) setFinished(true);
    } finally {
      reading.current = false;
    }
  }, [jobId]);

  useEffect(() => {
    pull();
  }, [pull, live, finished]);

  usePoll(pull, INTERVAL, !!jobId && (live || !finished));

  return { lines: buffer.current.lines, total: buffer.current.total, revision, finished, status, noWorker, waiting };
}

export function LiveLog({ jobId, live, title = "Run log", className, maxHeight = "max-h-72" }: { jobId: string | null; live: boolean; title?: string; className?: string; maxHeight?: string }) {
  const { lines, total, revision, finished, noWorker, waiting } = useJobLog(jobId, live);
  const running = live && !finished;
  const empty = noWorker ? `No worker is running for ${noWorker} jobs. Start one, or ask an owner to check Settings › Instance.` : waiting ? `Queued: ${waiting}.` : running ? "Waiting for the worker…" : "No output recorded.";

  return <LogView lines={lines} total={total} revision={revision} running={running} spinner={running && !noWorker} empty={empty} title={title} className={className} maxHeight={maxHeight} />;
}
