import type { Protection, ProtectionState, RuleMode } from "@/lib/protection";

export type Setting = "default" | "on" | "off";

export const MODE_LABEL: Record<RuleMode, string> = { native: "Enforced by the host", check: "Required check", inactive: "Not active" };
export const MODE_TONE: Record<RuleMode, "success" | "info" | "warning"> = { native: "success", check: "info", inactive: "warning" };

export function settingOf(p: Pick<Protection, "enforce" | "source">): Setting {
  if (p.source === "organization") return "default";
  return p.enforce ? "on" : "off";
}

export function enforceOf(setting: Setting): boolean | null {
  return setting === "default" ? null : setting === "on";
}

export function weakens(p: Pick<Protection, "enforce" | "organization_default">, setting: Setting): boolean {
  const next = enforceOf(setting);
  return p.enforce && !(next ?? p.organization_default);
}

export function counts(state: ProtectionState | null | undefined): Record<RuleMode, number> {
  const out: Record<RuleMode, number> = { native: 0, check: 0, inactive: 0 };
  for (const r of state?.rules ?? []) if (r.mode in out) out[r.mode as RuleMode] += 1;
  return out;
}

export function unavailableOf(state: ProtectionState | null | undefined): boolean {
  return state?.unavailable === "plan";
}

export type SummaryPart = { mode: RuleMode; count: number; text: string };
export type Summary = { tone: "success" | "warning" | "neutral" | "danger"; label: string; detail: string; parts?: SummaryPart[] };

const HOSTS: Record<string, string> = { github: "GitHub", gitlab: "GitLab", bitbucket: "Bitbucket" };

export function hostName(host: string): string {
  return HOSTS[host] ?? host;
}

export function partsOf(state: ProtectionState): SummaryPart[] {
  const n = counts(state);
  const all: SummaryPart[] = [
    { mode: "native", count: n.native, text: `${n.native} active on ${hostName(state.host)}` },
    { mode: "check", count: n.check, text: `${n.check} via required checks` },
    { mode: "inactive", count: n.inactive, text: `${n.inactive} off` },
  ];
  return all.filter((p) => p.count > 0);
}

export function rulesLine(state: ProtectionState): string {
  const total = state.rules.length;
  return [`${total} ${total === 1 ? "rule" : "rules"}`, ...partsOf(state).map((p) => p.text)].join(" · ");
}

export function summaryOf(p: Protection | null): Summary {
  if (!p) return { tone: "neutral", label: "Unknown", detail: "The platform could not read the protection of this app." };
  const state: ProtectionState | null | undefined = p.state;
  if (!p.enforce) {
    if (state?.active) return { tone: "neutral", label: "Not enforced", detail: "The host still has rules applied earlier; the platform no longer keeps them." };
    return { tone: "neutral", label: "Not enforced", detail: "The code host does not enforce git-flow for this app; hooks and CI checks only." };
  }
  if (!state) return { tone: "warning", label: "Pending", detail: "Enforced but not applied yet: the next hourly check applies it, or Apply now in the app Settings." };
  if (unavailableOf(state)) return { tone: "neutral", label: "Not available", detail: "Private repositories on GitHub Free can't have rulesets." };
  if (state.error && !state.active) return { tone: "danger", label: "Not active", detail: state.error };
  if (state.error) return { tone: "warning", label: "Not kept", detail: `Rules are on the host, but the platform cannot keep them: ${state.error}` };
  const n = counts(state);
  if (state.drift.length > 0) return { tone: "warning", label: "Drifted", detail: `${state.drift.length} difference(s) from the policy; the next check puts them back.` };
  return { tone: n.inactive > 0 ? "warning" : "success", label: n.inactive > 0 ? "Partly active" : "Active", detail: rulesLine(state), parts: partsOf(state) };
}
