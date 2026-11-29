import type { PipelineRunDetail } from "@/lib/ci-kinds";

export type RunProgress = { status: string; stages: string[][]; inputs: number; waiting: string | null };

export function progressOf(detail: PipelineRunDetail): RunProgress {
  return {
    status: detail.run.status,
    stages: (detail.stages ?? []).map((s) => [s.id, s.status]),
    inputs: detail.pendingInputs?.length ?? 0,
    waiting: detail.waiting,
  };
}

export function progressSignature(progress: RunProgress): string {
  return JSON.stringify(progress);
}
