import type { RolloutView } from "./rollout-panel";
import type { RunRollout } from "./load";

export type RunStatus = { jobStatus: string; rollouts: RolloutView[] };

export type RunsStatus = { jobs: { id: string; status: string }[]; rollouts: Record<string, RunRollout> };

export function runSignature({ jobStatus, rollouts }: RunStatus): string {
  return JSON.stringify([jobStatus, rollouts.map((r) => [r.id, r.status, r.traffic ?? null, r.steps.map((s) => [s.id, s.status])])]);
}

export function runsSignature({ jobs, rollouts }: RunsStatus): string {
  return JSON.stringify(jobs.map((j) => [j.id, j.status, rollouts[j.id]?.status ?? null]));
}
