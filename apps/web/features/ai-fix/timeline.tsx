import type { AiFixRunRow as AiFixRun } from "@/lib/v1";

export const ENDED: AiFixRun["status"][] = ["pr_opened", "ready", "unverified", "no_pr", "failed", "cancelled"];

export const STATUS: Record<AiFixRun["status"], string> = {
  queued: "Queued",
  running: "Running",
  waiting_ci: "CI running",
  pr_opened: "Pull request opened",
  ready: "Ready for review",
  unverified: "Unverified",
  no_pr: "No pull request",
  failed: "Failed",
  cancelled: "Cancelled",
};

type Step = { at: string; step: string; detail?: string };

export function stepLabel(step: Step, run: Pick<AiFixRun, "pull_request">): string {
  const pr = run.pull_request ? `PR #${run.pull_request.number}` : "Pull request";
  switch (step.step) {
    case "analyzing": return "Analyzing";
    case "pr_opened": return `${step.detail?.startsWith("#") ? `PR ${step.detail}` : pr} opened`;
    case "on_pull_request": return `Working on PR ${step.detail ?? ""}`.trim();
    case "ci_running": return "CI running";
    case "attempt": return `Attempt ${(step.detail ?? "").split(":")[0] || "again"}`;
    case "ready": return "Ready for review";
    case "unverified": return "Unverified";
    case "failed": return "Failed";
    case "no_pr": return "No pull request";
    case "cancelled": return "Cancelled";
    default: return step.step;
  }
}

export function AiFixTimeline({ run }: { run: AiFixRun }) {
  const steps = (run.events ?? []) as Step[];
  if (steps.length === 0) return null;
  const last = steps.length - 1;

  return (
    <ol aria-label="Run timeline" className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
      {steps.map((s, i) => (
        <li key={`${s.at}-${i}`} className="inline-flex items-center gap-2">
          <span className={i === last ? "text-foreground" : "text-secondary"} title={s.detail || undefined}>{stepLabel(s, run)}</span>
          {i < last && <span aria-hidden className="text-secondary">→</span>}
        </li>
      ))}
      {run.mode === "ci" && run.status === "waiting_ci" && run.attempt > 0 && (
        <li className="text-secondary">· attempt {run.attempt} of {run.max_attempts}</li>
      )}
    </ol>
  );
}
