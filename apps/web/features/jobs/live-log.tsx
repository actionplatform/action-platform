"use client";

import { ArrowDownToLine, Loader2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/lib/use-poll";
import { jobLogs } from "./actions";
import { LogBuffer } from "./log-buffer";
import { cn } from "@/lib/utils";
import { CopyButton } from "@/components/ui/copy-button";

const INTERVAL = 3000;
const WINDOW = 300;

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
  const box = useRef<HTMLPreElement>(null);
  const [follow, setFollow] = useState(true);
  const [shown, setShown] = useState(WINDOW);
  const text = lines.map((l) => l.line).join("\n");
  const visible = lines.length > shown ? lines.slice(-shown) : lines;
  const running = live && !finished;

  useEffect(() => {
    if (!follow || !box.current) return;
    box.current.scrollTop = box.current.scrollHeight;
  }, [revision, follow]);

  const onScroll = () => {
    const el = box.current;
    if (!el) return;
    setFollow(el.scrollHeight - el.scrollTop - el.clientHeight < 24);
  };

  return (
    <section className={cn("min-w-0", className)} aria-live={running ? "polite" : undefined}>
      <div className="mb-1.5 flex items-center gap-2">
        <span className="text-xs text-secondary">{title}</span>
        {running && !noWorker && <Loader2 className="size-3 animate-spin text-secondary" aria-label="running" />}
        <span className="ml-auto flex items-center gap-1">
          {!follow && lines.length > 0 && <Button size="icon" variant="ghost" aria-label="Jump to the end" onClick={() => { setFollow(true); if (box.current) box.current.scrollTop = box.current.scrollHeight; }}><ArrowDownToLine className="size-3.5" strokeWidth={1.75} /></Button>}
          {text && <CopyButton text={text} label="Copy log" size="icon" />}
        </span>
      </div>
      {total > visible.length && (
        <div className="mb-1.5 flex items-center gap-2 text-xs text-secondary">
          <span>Showing last {visible.length} of {total} lines</span>
          {lines.length > visible.length && <Button size="sm" variant="ghost" onClick={() => setShown((n) => n + WINDOW)}>Show earlier</Button>}
        </div>
      )}
      <pre ref={box} onScroll={onScroll} tabIndex={0} className={cn("overflow-auto rounded-lg border border-border bg-background p-3 font-mono text-xs leading-5 text-secondary [overflow-wrap:anywhere] whitespace-pre-wrap focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground", maxHeight)}>
        {lines.length === 0 ? (
          <span className="text-muted-foreground">{noWorker ? `No worker is running for ${noWorker} jobs. Start one, or ask an owner to check Settings › Instance.` : waiting ? `Queued: ${waiting}.` : running ? "Waiting for the worker…" : "No output recorded."}</span>
        ) : (
          visible.map((l) => <span key={l.seq} className={cn("block", l.line.startsWith("$ ") && "text-foreground")}>{l.line || " "}</span>)
        )}
      </pre>
    </section>
  );
}
