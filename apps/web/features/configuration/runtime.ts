import type { Grants } from "@/lib/permissions";
import type { ChangeMode, RuntimeOptionRow, RuntimeRow, RuntimeState } from "@/lib/v1";
import { startBlocker } from "./change-runs";

export const RUNTIME_STATUS: Record<RuntimeState, { label: string; tone: "neutral" | "success" | "warning" | "danger" }> = {
  unset: { label: "Not set", tone: "neutral" },
  ok: { label: "OK", tone: "success" },
  deprecating: { label: "Deprecating", tone: "warning" },
  mismatch: { label: "Mismatch", tone: "danger" },
  unsupported: { label: "Unsupported", tone: "danger" },
};

export function problemsOf(view: RuntimeRow): { detail: string; fix: string | null }[] {
  const found = new Map<string, string | null>();
  for (const check of view.targets.flatMap((t) => t.checks)) {
    const detail = check.detail ?? "";
    if (!check.ok && !found.has(detail)) found.set(detail, check.fix ?? null);
  }
  return [...found].map(([detail, fix]) => ({ detail, fix }));
}

export function optionLabel(option: RuntimeOptionRow): string {
  return option.deprecates ? `${option.label} · deprecated ${option.deprecates}` : option.label;
}

export function changeBlocker(view: RuntimeRow, can: Grants, mode: ChangeMode, next: string): string | null {
  const role = startBlocker(can, mode, false);
  if (role) return role;
  if (!can["app.release"] && view.guarded_targets.length > 0) return `${view.guarded_targets.join(", ")} serves a scope of criticality medium or above: changing the runtime needs release permission.`;
  if (!next.trim()) return "Pick a runtime.";
  if (next === view.configured) return `${next} is the current runtime.`;
  return null;
}
