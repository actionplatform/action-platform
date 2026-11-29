"use client";

import { Loader2, Sparkles } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import type { AiTaskOutcomeRow } from "@/lib/v1";
import { useAiTask } from "./use-ai-task";

type Props = {
  projectId: string;
  appId: string;
  task: string;
  available: boolean;
  params?: Record<string, unknown>;
  label?: string;
  onResult?: (result: AiTaskOutcomeRow) => void;
  children?: (result: AiTaskOutcomeRow) => ReactNode;
};

export function AiSuggestion({ projectId, appId, task, available, params, label = "Suggest with AI", onResult, children }: Props) {
  const run = useAiTask(projectId, appId, task);
  const delivered = useRef<string | null>(null);

  useEffect(() => {
    if (!run.result || !onResult || delivered.current === run.result.result_id) return;
    delivered.current = run.result.result_id ?? run.result.digest;
    onResult(run.result);
  }, [run.result, onResult]);

  if (!available) return null;

  const last = run.lines.slice(-3);

  return (
    <div className="space-y-2 text-sm">
      <Button size="sm" variant="outline" disabled={run.running} onClick={() => run.start(params)}>
        {run.running ? <Loader2 className="size-3.5 animate-spin" /> : <Sparkles className="size-3.5" strokeWidth={1.75} />}
        {run.running ? "Suggesting…" : run.result ? "Suggest again" : label}
      </Button>
      {run.running && last.length > 0 && (
        <pre aria-live="polite" className="max-h-24 overflow-auto rounded-md border border-border px-3 py-2 font-mono text-[12px] text-secondary">{last.join("\n")}</pre>
      )}
      {run.error && <p role="alert" className="text-[13px] text-status-bad">{run.error}</p>}
      {run.result && (
        <div className="space-y-2">
          {children?.(run.result)}
          <p className="text-[12px] text-secondary">
            A proposal from {run.result.provider}/{run.result.model}{run.result.reused ? ", reused from an earlier answer to the same input" : ""}. Review it before you apply anything.
          </p>
          {run.result.dropped.length > 0 && (
            <div className="rounded-md border border-border px-3 py-2">
              <p className="text-[12px] text-secondary">Left out by the platform&apos;s checks:</p>
              <ul className="mt-1 space-y-0.5 text-[12px]">
                {run.result.dropped.map((d) => <li key={`${d.field}:${d.reason}`}><span className="font-mono">{d.field}</span>: {d.reason}</li>)}
              </ul>
            </div>
          )}
          {run.result.notices.length > 0 && (
            <ul className="space-y-0.5 text-[12px] text-secondary">
              {run.result.notices.map((n) => <li key={n}>{n}</li>)}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
