"use client";

import { useCallback, useEffect, useState } from "react";
import { useJobLog } from "@/features/jobs";
import type { AiTaskOutcomeRow } from "@/lib/v1";
import { readAiTask, startAiTask } from "./actions";

export type AiTaskState = {
  start: (params?: Record<string, unknown>) => void;
  reset: () => void;
  jobId: string | null;
  running: boolean;
  lines: string[];
  result: AiTaskOutcomeRow | null;
  error: string | null;
};

export function useAiTask(projectId: string, appId: string, task: string): AiTaskState {
  const [jobId, setJobId] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [result, setResult] = useState<AiTaskOutcomeRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [armed, setArmed] = useState<string | null>(null);
  const log = useJobLog(jobId, !!jobId);
  const done = !!jobId && armed === jobId && log.finished;

  const start = useCallback(
    (params: Record<string, unknown> = {}) => {
      setError(null);
      setResult(null);
      setStarting(true);
      startAiTask(projectId, appId, task, params).then((r) => {
        setStarting(false);
        if (r.ok) setJobId(r.data.job_id);
        else setError(r.error);
      });
    },
    [projectId, appId, task],
  );

  const reset = useCallback(() => {
    setJobId(null);
    setResult(null);
    setError(null);
  }, []);

  useEffect(() => {
    if (jobId && !log.finished) setArmed(jobId);
  }, [jobId, log.finished]);

  useEffect(() => {
    if (!jobId || !done) return;
    let alive = true;
    readAiTask(projectId, appId, jobId).then((r) => {
      if (!alive) return;
      if (!r.ok) setError(r.error);
      else if (r.data.result) setResult(r.data.result);
      else if (r.data.status !== "done") setError(r.data.error || `The suggestion ${r.data.status}.`);
    });
    return () => { alive = false; };
  }, [projectId, appId, jobId, done]);

  return {
    start,
    reset,
    jobId,
    running: starting || (!!jobId && !done),
    lines: log.lines.map((l) => l.line),
    result,
    error,
  };
}
