"use client";

import { ArrowDownToLine, Loader2 } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import type { LogLine } from "@/lib/log-buffer";
import { cn } from "@/lib/utils";

const WINDOW = 300;

type Props = {
  lines: LogLine[];
  total: number;
  revision: number;
  running: boolean;
  empty: ReactNode;
  title?: string;
  spinner?: boolean;
  className?: string;
  maxHeight?: string;
};

export function LogView({ lines, total, revision, running, empty, title = "Run log", spinner = running, className, maxHeight = "max-h-72" }: Props) {
  const box = useRef<HTMLPreElement>(null);
  const [follow, setFollow] = useState(true);
  const [shown, setShown] = useState(WINDOW);
  const text = lines.map((l) => l.line).join("\n");
  const visible = lines.length > shown ? lines.slice(-shown) : lines;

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
        {spinner && <Loader2 className="size-3 animate-spin text-secondary motion-reduce:animate-none" aria-label="running" />}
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
          <span className="text-muted-foreground">{empty}</span>
        ) : (
          visible.map((l) => <span key={l.seq} className={cn("block", l.line.startsWith("$ ") && "text-foreground")}>{l.line || " "}</span>)
        )}
      </pre>
    </section>
  );
}
