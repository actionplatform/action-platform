import type { DeployKindRow, DeployTargetList, DeployTargetRequest, DeployTargetRow } from "@/lib/v1";

export const EMBEDDED = ["github_actions", "gitlab_ci", "bitbucket_pipelines"] as const;

const RUNNERS: Record<string, string> = { platform: "Platform", github_actions: "GitHub Actions", gitlab_ci: "GitLab CI", bitbucket_pipelines: "Bitbucket Pipelines", manual: "Manual", jenkins: "Jenkins" };

export function runnerName(runBy: string): string {
  return RUNNERS[runBy] ?? runBy;
}

export function runnerLabel(t: Pick<DeployTargetRow, "run_by" | "workflow" | "job">): string {
  if (t.run_by === "platform") return "Platform";
  const unit = t.workflow || t.job;
  return unit ? `${runnerName(t.run_by)} · ${unit}` : runnerName(t.run_by);
}

export function scopesLabel(stages: string[]): string {
  return stages.length === 0 ? "All scopes" : stages.join(", ");
}

export const OVERLAY_LABEL: Record<DeployTargetRow["overlay"], { label: string; tone: "neutral" | "success" | "warning" | "info" }> = {
  not_needed: { label: "No overlay", tone: "neutral" },
  missing: { label: "Overlay not applied", tone: "warning" },
  pending: { label: "Pending changes", tone: "info" },
  applied: { label: "Applied", tone: "success" },
};

export type Form = {
  name: string;
  kind: string;
  stages: string[];
  runBy: string;
  workflow: string;
  job: string;
  versionParameter: string;
  overlay: boolean;
};

export function formOf(data: DeployTargetList, row: DeployTargetRow | null): Form {
  if (row) {
    return { name: row.name, kind: row.kind, stages: row.stages, runBy: row.run_by, workflow: row.workflow, job: row.job, versionParameter: row.version_parameter, overlay: row.overlay === "missing" };
  }
  const first = data.kinds.find((k) => k.connected) ?? null;
  return { name: first?.kind ?? "", kind: first?.kind ?? "", stages: [], runBy: "platform", workflow: "", job: "", versionParameter: "", overlay: !!first?.overlay };
}

export function requestOf(form: Form, row: DeployTargetRow | null): DeployTargetRequest {
  const ci = form.runBy !== "platform";
  const server = ci && !(EMBEDDED as readonly string[]).includes(form.runBy);
  return {
    name: form.name.trim() || form.kind,
    kind: form.kind,
    run_by: form.runBy,
    stages: form.stages,
    workflow: ci && !server ? form.workflow.trim() || null : null,
    job: server ? form.job.trim() || null : null,
    version_parameter: ci ? form.versionParameter.trim() || null : null,
    stage_parameter: row?.stage_parameter || null,
    observe: row?.observe ?? null,
    options: row?.options ?? {},
    overlay: form.overlay,
  };
}

export function guardedOf(data: DeployTargetList, stages: string[]): string[] {
  return data.guarded_scopes.filter((s) => stages.length === 0 || stages.includes(s));
}

export function refusal(form: Form, data: DeployTargetList, row: DeployTargetRow | null, release = true): string | null {
  const name = form.name.trim() || form.kind;
  if (!form.kind) return "Pick a kind.";
  const guarded = release ? [] : guardedOf(data, form.stages);
  if (guarded.length > 0) return `${guarded.join(", ")} ${guarded.length === 1 ? "is" : "are"} of criticality medium or above: a target serving ${guarded.length === 1 ? "it" : "them"} needs release permission. Pick other scopes.`;
  if (data.targets.some((t) => t.name === name && t.name !== row?.name)) return `A target named ${name} already exists.`;
  if (form.runBy !== "platform" && (EMBEDDED as readonly string[]).includes(form.runBy) && !form.workflow.trim()) return "Name the workflow file the CI runs.";
  const clash = data.targets.find((t) => t.name !== row?.name && t.run_by === "platform" && form.runBy === "platform" && t.kind === form.kind && shared(t.stages, form.stages, data.scopes).length > 0);
  if (clash) return `${clash.name} is also run by the platform for ${form.kind} and serves ${shared(clash.stages, form.stages, data.scopes).join(", ")}: give each its own scopes.`;
  return null;
}

function shared(a: string[], b: string[], all: string[]): string[] {
  const every = all.length ? all : ["every scope"];
  const left = a.length ? a : every;
  const right = b.length ? b : every;
  return left.filter((s) => right.includes(s));
}

export function kindOf(data: DeployTargetList, kind: string): DeployKindRow | null {
  return data.kinds.find((k) => k.kind === kind) ?? null;
}

export function overlaps(data: DeployTargetList): { scope: string; targets: string[] }[] {
  return Object.entries(data.overlaps).filter(([, names]) => names.length > 1).map(([scope, targets]) => ({ scope, targets }));
}
