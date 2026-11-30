import type { Grants } from "@/lib/permissions";
import type { ChangeMode, ChangeRunRow } from "@/lib/v1";

export type ChangeFlow = { defaultMode: ChangeMode; scopes: string[] };
export type StageState = "done" | "current" | "stopped" | "skipped" | "todo";
export type Stage = { id: string; label: string; state: StageState; detail: string };

export const FLOW_ABOUT: Record<ChangeMode, string> = {
  automatic: "One run opens an issue, commits on chore/<issue>-<slug> from the git-flow base, audits git-flow and opens the pull request, then waits on its CI and merges it once CI is green, the reviews are in and git-flow passes. A gate that refuses stops the run at that step with the reason and leaves the pull request open; the rest is then yours.",
  manual: "The run opens the issue, the branch, the commit and the pull request, then stops. Merge it from the app's page once its merge plan is ok, then release and deploy from their pages.",
};

const ACTIVE = new Set(["queued", "running", "waiting_ci", "releasing", "deploying"]);
const STOPPED = new Set(["blocked", "failed"]);

const STAGES: { id: string; label: string; done: string[]; stopped: string[] }[] = [
  { id: "issue", label: "Issue", done: ["issue"], stopped: [] },
  { id: "branch", label: "Branch", done: ["branch"], stopped: [] },
  { id: "commit", label: "Commit", done: ["commit"], stopped: [] },
  { id: "pull_request", label: "Pull request", done: ["pull_request"], stopped: [] },
  { id: "ci", label: "CI", done: ["ci_passed"], stopped: ["ci_failed"] },
  { id: "merged", label: "Merged", done: ["merged"], stopped: ["merge_blocked"] },
  { id: "release", label: "Release", done: ["released"], stopped: ["release_failed"] },
  { id: "deploy", label: "Deploy", done: ["deployed"], stopped: ["readiness_blocked", "deploy_failed"] },
];

export function isActive(run: Pick<ChangeRunRow, "status">): boolean {
  return ACTIVE.has(run.status);
}

export function needsAttention(run: Pick<ChangeRunRow, "status">): boolean {
  return run.status !== "done";
}

function currentOf(run: ChangeRunRow): string | null {
  if (run.status === "waiting_ci") return "ci";
  if (run.status === "releasing") return run.release_tag ? "deploy" : "release";
  if (run.status === "deploying") return "deploy";
  return null;
}

export function timelineOf(run: ChangeRunRow): Stage[] {
  const last = new Map(run.events.map((e) => [e.step, e.detail ?? ""]));
  const stages = STAGES.filter((s) => (s.id === "release" ? run.release : s.id === "deploy" ? !!run.scope : true));
  const current = currentOf(run);
  const out: Stage[] = stages.map((s) => {
    const done = s.done.find((d) => last.has(d));
    const stop = s.stopped.find((d) => last.has(d));
    if (done) return { id: s.id, label: s.label, state: "done", detail: last.get(done) ?? "" };
    if (stop) return { id: s.id, label: s.label, state: "stopped", detail: last.get(stop) ?? "" };
    if (s.id === current) return { id: s.id, label: s.label, state: "current", detail: s.id === "ci" ? "Waiting on the checks" : s.id === "release" ? "Releasing" : "Waiting on readiness and the deploy" };
    return { id: s.id, label: s.label, state: "todo", detail: "" };
  });
  const merged = out.find((s) => s.id === "merged")?.state === "done";
  const ci = out.find((s) => s.id === "ci");
  if (ci && merged && ci.state === "todo") { ci.state = "skipped"; ci.detail = run.mode === "manual" ? "Checked by the merge plan" : "No check required"; }
  if (STOPPED.has(run.status) && !out.some((s) => s.state === "stopped")) {
    const next = out.find((s) => s.state === "todo" || s.state === "current");
    if (next) { next.state = "stopped"; next.detail = run.reason ?? ""; }
  }
  if (ACTIVE.has(run.status) && !out.some((s) => s.state === "current")) {
    const next = out.find((s) => s.state === "todo");
    if (next) next.state = "current";
  }
  return out;
}

export function startBlocker(can: Grants, mode: ChangeMode, release: boolean): string | null {
  if (!can["app.configure"]) return "Your role cannot change the configuration.";
  if (!can["app.flow"]) return "Your role cannot commit or open pull requests.";
  if ((mode === "automatic" || release) && !can["app.release"]) return "Automatic merges the pull request, which needs a role that can release.";
  return null;
}

export function mergeBlocker(can: Grants, run: ChangeRunRow, problems: string[] | null): string | null {
  if (!can["app.release"]) return "Your role cannot merge: merging needs a role that can release.";
  if (!run.mergeable) return isActive(run) ? "The run merges by itself or stops with the reason." : "The run has no open pull request to merge.";
  if (problems && problems.length) return problems.join("; ");
  return null;
}
