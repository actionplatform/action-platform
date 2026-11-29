import type { Schemas } from "@/lib/api";

export type AdoptionRow = Schemas["AdoptionRow"];

export type InstallPlan = {
  type: string;
  language: string;
  ci: string;
  detected_ci: string[];
  created: string[];
  kept: string[];
  warnings: string[];
  version: string;
  version_source: string;
  base: string;
  branch: string;
};

export type InstallResult = {
  app_id: string;
  name: string;
  state: string;
  skipped: boolean;
  reason: string | null;
  pull_request: { number: number; url: string } | null;
  plan: InstallPlan | null;
};

export type InstallRun = { dry_run: boolean; branch: string; apps: InstallResult[]; opened: number; skipped: number; failed: number };

export type Tone = "neutral" | "ok" | "warning" | "danger" | "success";

export function stateLabel(row: { state: string; reason?: string | null; pull_request?: { number: number } | null }): { label: string; tone: Tone } {
  switch (row.state) {
    case "installed":
      return { label: "installed", tone: "success" };
    case "pr_open":
      return { label: row.pull_request ? `install PR #${row.pull_request.number} open` : "install PR open", tone: "ok" };
    case "missing":
      return { label: "no platform.toml", tone: "warning" };
    case "failed":
      return { label: row.reason ? `failed: ${row.reason}` : "failed", tone: "danger" };
    default:
      return { label: "not checked", tone: "neutral" };
  }
}

export function fixable(row: { state: string; reason?: string | null }): boolean {
  return row.state === "failed" && !!row.reason?.startsWith("unknown language");
}

export function selectable(row: AdoptionRow): boolean {
  return row.state !== "installed" && row.state !== "pr_open";
}

export function toOpen(run: InstallRun | null): InstallResult[] {
  return (run?.apps ?? []).filter((a) => a.state === "missing" && a.plan !== null);
}

export type Setting = { type: string; language: string; ci: string };

export type Step = 1 | 2 | 3 | 4;

export const STEPS: { title: string; hint: (count: number) => string }[] = [
  { title: "Choose apps", hint: (n) => `${n} selected` },
  { title: "Settings", hint: () => "type, language, CI" },
  { title: "Review plans", hint: (n) => `${n} ${n === 1 ? "plan" : "plans"}` },
  { title: "Open pull requests", hint: () => "nothing merges by itself" },
];

export function initialSetting(row: AdoptionRow, defaultType: string): Setting {
  return { type: defaultType, language: row.language ?? "", ci: row.ci ?? "" };
}

export function installBody(apps: { id: string; setting: Setting }[], dryRun: boolean): Schemas["ProjectInstallRequest"] {
  return {
    apps: apps.map(({ id, setting }) => ({ app_id: id, type: setting.type, language: setting.language || null, ci: setting.ci || null })),
    type: "web",
    code: "platform",
    dry_run: dryRun,
  };
}

export function checkBody(ids: string[], type: string): Schemas["ProjectInstallRequest"] {
  return { apps: ids.map((app_id) => ({ app_id, type })), type, code: "platform", dry_run: true };
}

export function checkedAgo(checkedAt: string | null | undefined, now: number = Date.now()): string | null {
  if (!checkedAt) return null;
  const seconds = Math.max(0, Math.round((now - new Date(checkedAt).getTime()) / 1000));
  if (Number.isNaN(seconds)) return null;
  if (seconds < 60) return "checked just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `checked ${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `checked ${hours} h ago`;
  return `checked ${Math.floor(hours / 24)} d ago`;
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}
