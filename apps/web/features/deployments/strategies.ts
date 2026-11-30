import { formatDuration } from "@/lib/time";

export type JsonSchema = {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  minItems?: number;
  properties?: Record<string, JsonSchema>;
  items?: JsonSchema;
  required?: string[];
};

export type StrategyDef = { id: string; label: string; description: string; config_schema: JsonSchema; needs?: string[] };
export type StrategySupport = { id: string; supported: boolean; reason?: string | null; native?: boolean; missing?: string[] };
export type Safety = { auto_rollback: boolean; manual_approval: boolean; skip_approval_on_first_deploy: boolean; bake_seconds: number };
export type Config = Record<string, unknown>;
export type CanaryStep = { weight: number; pause_seconds: number };

export type DeploymentStep = {
  id: string;
  position: number;
  kind: string;
  status: string;
  job_id?: string | null;
  target_percent?: number | null;
  params?: Record<string, unknown> | null;
  started_at?: string | null;
  finished_at?: string | null;
  result?: { ok?: boolean; detail?: string; data?: Record<string, unknown> } | null;
};

export const DEFAULT_STRATEGY = "recreate";

export const STRATEGY_COPY: Record<string, { label: string; text: string }> = {
  recreate: { label: "Recreate", text: "Replace all instances at once." },
  rolling: { label: "Rolling", text: "Gradually replace existing instances." },
  blue_green: { label: "Blue-Green", text: "Switch traffic between environments." },
  canary: { label: "Canary", text: "Progressively shift production traffic." },
  shadow: { label: "Shadow", text: "Mirror traffic to a new version." },
};

export const STRATEGY_ORDER = ["recreate", "rolling", "blue_green", "canary", "shadow"];

export const labelOf = (id: string | null | undefined, fallback?: string): string => (id ? (STRATEGY_COPY[id]?.label ?? fallback ?? id) : "Recreate");

export const FALLBACK_STRATEGIES: StrategyDef[] = STRATEGY_ORDER.map((id) => ({ id, label: STRATEGY_COPY[id].label, description: STRATEGY_COPY[id].text, config_schema: { type: "object", properties: {} } }));

export const FALLBACK_SAFETY: JsonSchema = {
  type: "object",
  properties: {
    auto_rollback: { type: "boolean", default: true },
    manual_approval: { type: "boolean", default: false },
    skip_approval_on_first_deploy: { type: "boolean", default: false },
    bake_seconds: { type: "integer", minimum: 0, default: 0 },
  },
};

export function defaultOf(schema: JsonSchema): unknown {
  if (schema.default !== undefined) return structuredClone(schema.default);
  if (schema.type === "object") return Object.fromEntries(Object.entries(schema.properties ?? {}).map(([k, s]) => [k, defaultOf(s)]));
  if (schema.type === "array") return [];
  if (schema.type === "boolean") return false;
  if (schema.type === "integer" || schema.type === "number") return schema.minimum ?? 0;
  return "";
}

export function defaultsOf(schema: JsonSchema | undefined): Config {
  return schema ? (defaultOf({ ...schema, default: undefined }) as Config) : {};
}

export function safetyDefaults(schema: JsonSchema | undefined): Safety {
  const found = defaultsOf(schema ?? FALLBACK_SAFETY);
  return { auto_rollback: found.auto_rollback !== false, manual_approval: found.manual_approval === true, skip_approval_on_first_deploy: found.skip_approval_on_first_deploy === true, bake_seconds: typeof found.bake_seconds === "number" ? found.bake_seconds : 0 };
}

export function supportOf(list: StrategySupport[] | null, id: string): StrategySupport {
  return list?.find((s) => s.id === id) ?? { id, supported: id === DEFAULT_STRATEGY || list === null };
}

export function weightPath(steps: CanaryStep[]): string {
  const weights = steps.map((s) => s.weight).filter((w) => Number.isFinite(w));
  return weights.length > 0 ? weights.map((w) => `${w}%`).join(" → ") : "—";
}

export function canaryError(steps: CanaryStep[]): string | null {
  if (steps.length === 0) return "Add at least one step.";
  if (steps.some((s) => !Number.isInteger(s.weight) || s.weight < 1 || s.weight > 100)) return "Each weight is between 1 and 100.";
  if (steps.some((s) => !Number.isInteger(s.pause_seconds) || s.pause_seconds < 0)) return "A pause cannot be negative.";
  if (steps[steps.length - 1].weight !== 100) return "The last step must reach 100%.";
  return null;
}

export function configSummary(id: string | null | undefined, config: Config | null | undefined): string[] {
  const c = config ?? {};
  const num = (k: string) => (typeof c[k] === "number" ? (c[k] as number) : null);
  const out: string[] = [];
  if (id === "rolling") {
    if (num("batch_percent") !== null) out.push(`${num("batch_percent")}% per batch`);
    if (num("pause_seconds") !== null) out.push(`${formatDuration(num("pause_seconds")!)} between batches`);
  } else if (id === "blue_green") {
    if (num("bake_seconds") !== null) out.push(`${formatDuration(num("bake_seconds")!)} bake`);
    if (num("keep_old_seconds") !== null) out.push(`keep old ${formatDuration(num("keep_old_seconds")!)}`);
  } else if (id === "canary") {
    const steps = Array.isArray(c.steps) ? (c.steps as CanaryStep[]) : [];
    if (steps.length > 0) out.push(weightPath(steps));
  } else if (id === "shadow") {
    if (num("duration_seconds") !== null) out.push(`mirror for ${formatDuration(num("duration_seconds")!)}`);
  }
  return out;
}

export const STEP_LABELS: Record<string, string> = {
  deploy_new: "Deploy new version",
  shift: "Shift traffic",
  mirror: "Mirror traffic",
  replace: "Replace instances",
  retire_old: "Retire old version",
  rollback: "Roll back",
  health: "Health check",
  pause: "Wait",
  approval: "Manual approval",
  native: "Run natively",
};

export const stepLabel = (kind: string): string => STEP_LABELS[kind] ?? kind.replace(/_/g, " ");

export function stepWeight(step: DeploymentStep): number | null {
  if (step.kind !== "shift" && step.kind !== "replace") return null;
  if (typeof step.target_percent === "number") return step.target_percent;
  const p = step.params ?? {};
  if (step.kind === "shift" && typeof p.weight === "number") return p.weight;
  if (step.kind === "replace" && typeof p.upto === "number") return p.upto;
  return null;
}

export type StepTone = "done" | "active" | "failed" | "waiting" | "skipped";

export function stepTone(status: string): StepTone {
  if (status === "succeeded") return "done";
  if (status === "running") return "active";
  if (status === "failed") return "failed";
  if (status === "waiting") return "waiting";
  return "skipped";
}

export function stepDetail(step: DeploymentStep): string | null {
  const p = step.params ?? {};
  if (step.status === "skipped" && step.result?.detail) return step.result.detail;
  if (step.kind === "pause" && typeof p.seconds === "number") return `${formatDuration(p.seconds)}${typeof p.reason === "string" ? ` · ${p.reason.replace(/_/g, " ")}` : ""}`;
  if (step.kind === "replace" && typeof p.batch_percent === "number") return `${p.batch_percent}% per batch`;
  if (step.kind === "mirror") return p.on === false ? "off" : "on";
  return null;
}

export function currentWeight(steps: DeploymentStep[]): number | null {
  let found: number | null = null;
  for (const s of steps) {
    const w = stepWeight(s);
    if (w !== null && stepTone(s.status) === "done") found = w;
  }
  const active = steps.find((s) => stepTone(s.status) === "active" && stepWeight(s) !== null);
  if (active) return found ?? 0;
  if (found === null && steps.some((s) => s.kind === "deploy_new" && stepTone(s.status) === "done")) return 0;
  return found;
}

const GROUPED_PAUSES = [undefined, "swap"];

export const SHIFTS = "shifts";

export type Cycle = { weight: number; steps: DeploymentStep[] };

export type TimelineItem =
  | { type: "step"; step: DeploymentStep }
  | { type: "shifts"; cycles: Cycle[] };

const isShift = (step: DeploymentStep) => step.kind === "shift" && stepWeight(step) !== null;

function follows(step: DeploymentStep): boolean {
  if (step.kind === "health") return true;
  return step.kind === "pause" && GROUPED_PAUSES.includes(step.params?.reason as string | undefined);
}

export function timelineOf(steps: DeploymentStep[]): TimelineItem[] {
  const items: TimelineItem[] = [];
  let i = 0;
  while (i < steps.length) {
    if (!isShift(steps[i])) {
      items.push({ type: "step", step: steps[i++] });
      continue;
    }
    const start = i;
    const cycles: Cycle[] = [];
    while (i < steps.length && isShift(steps[i])) {
      const cycle: DeploymentStep[] = [steps[i++]];
      while (i < steps.length && follows(steps[i])) cycle.push(steps[i++]);
      cycles.push({ weight: stepWeight(cycle[0])!, steps: cycle });
    }
    if (cycles.length >= 2) items.push({ type: "shifts", cycles });
    else for (const step of steps.slice(start, i)) items.push({ type: "step", step });
  }
  return items;
}

export type GroupTone = StepTone | "pending";

export function groupTone(steps: DeploymentStep[]): GroupTone {
  const tones = steps.map((s) => (s.status === "pending" ? "pending" : stepTone(s.status)));
  if (tones.includes("failed")) return "failed";
  if (tones.includes("active")) return "active";
  if (tones.includes("waiting")) return "waiting";
  if (tones.every((t) => t === "pending")) return "pending";
  if (tones.every((t) => t === "skipped")) return "skipped";
  return tones.includes("pending") ? "active" : "done";
}

export function skippedTogether(steps: DeploymentStep[]): { reason: string | null } | null {
  if (steps.length === 0 || !steps.every((s) => s.status === "skipped")) return null;
  const reasons = new Set(steps.map((s) => s.result?.detail ?? null));
  return reasons.size === 1 ? { reason: [...reasons][0] } : null;
}

export const cycleLabel = (cycle: Cycle): string => cycle.steps.map((s) => stepLabel(s.kind)).join(" · ");

export const ACTIVE_STATES =["running", "paused", "awaiting_approval", "rolling_back"];

export const STATE_TONES: Record<string, "danger" | "warning" | "success" | "neutral" | "info"> = {
  running: "warning",
  paused: "info",
  awaiting_approval: "info",
  rolling_back: "warning",
  rolled_back: "danger",
  aborted: "neutral",
  failure: "danger",
  success: "success",
  verified: "success",
};

export const STATE_LABELS: Record<string, string> = {
  running: "Running",
  paused: "Paused",
  awaiting_approval: "Awaiting approval",
  rolling_back: "Rolling back",
  rolled_back: "Rolled back",
  aborted: "Aborted",
  failure: "Failed",
  success: "Successful",
  verified: "Verified",
};

export type Control = "promote" | "pause" | "resume" | "abort";

export function controlsFor(state: string, canDeploy: boolean, steps: DeploymentStep[] = []): Control[] {
  if (!canDeploy) return [];
  const waiting = steps.some((s) => s.status === "waiting");
  switch (state) {
    case "running": return waiting ? ["promote", "pause", "abort"] : ["pause", "abort"];
    case "awaiting_approval": return ["promote", "pause", "abort"];
    case "paused": return ["resume", "abort"];
    default: return [];
  }
}

export function configError(schema: JsonSchema | undefined, config: Config): string | null {
  for (const [name, spec] of Object.entries(schema?.properties ?? {})) {
    const value = config[name];
    if (spec.type === "array" && name === "steps") {
      const found = canaryError((value as CanaryStep[]) ?? []);
      if (found) return found;
    } else if (spec.type === "integer" || spec.type === "number") {
      if (typeof value !== "number" || !Number.isFinite(value)) return `${name.replace(/_/g, " ")} needs a number.`;
      if (spec.minimum !== undefined && value < spec.minimum) return `${name.replace(/_/g, " ")} must be at least ${spec.minimum}.`;
      if (spec.maximum !== undefined && value > spec.maximum) return `${name.replace(/_/g, " ")} must be at most ${spec.maximum}.`;
    }
  }
  return null;
}

export function safetyError(safety: Safety): string | null {
  return Number.isInteger(safety.bake_seconds) && safety.bake_seconds >= 0 ? null : "Bake time must be zero or more seconds.";
}

export function rolloutOf(strategy: string, config: Config, safety: Safety, defaults: Safety): { strategy?: string; strategy_config?: Config; safety?: Safety } {
  const plain = strategy === DEFAULT_STRATEGY && safety.auto_rollback === defaults.auto_rollback && safety.manual_approval === defaults.manual_approval && safety.skip_approval_on_first_deploy === defaults.skip_approval_on_first_deploy && safety.bake_seconds === defaults.bake_seconds;
  return plain ? {} : { strategy, strategy_config: config, safety };
}
