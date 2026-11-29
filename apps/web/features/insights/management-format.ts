const MINUTE = 60;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

function trim(value: number): string {
  return value >= 10 ? String(Math.round(value)) : value.toFixed(1).replace(/\.0$/, "");
}

export function duration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  const s = Math.abs(seconds);
  if (s < MINUTE) return `${Math.round(s)} s`;
  if (s < HOUR) return `${Math.round(s / MINUTE)} min`;
  if (s < DAY) return `${trim(s / HOUR)} h`;
  const days = s / DAY;
  return `${trim(days)} ${days === 1 ? "day" : "days"}`;
}

export function percent(ratio: number | null | undefined): string {
  return ratio === null || ratio === undefined ? "—" : `${Math.round(ratio * 100)}%`;
}

export function count(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : String(Math.round(value));
}

export function perDay(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  if (value >= 1) return `${trim(value)} / day`;
  return `${trim(value * 7)} / week`;
}

export function milliseconds(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const total = Math.round(value / 1000);
  const minutes = Math.floor(total / 60);
  return minutes ? `${minutes}m ${String(total % 60).padStart(2, "0")}s` : `${total}s`;
}

export type Tone = "good" | "bad" | "neutral";

export function signed(delta: number | null | undefined, kind: "count" | "ratio" | "duration"): string | null {
  if (delta === null || delta === undefined) return null;
  const sign = delta > 0 ? "+" : delta < 0 ? "−" : "±";
  const size = Math.abs(delta);
  const text = kind === "ratio" ? `${Math.round(size * 100)} pp` : kind === "duration" ? duration(size) : String(Math.round(size));
  return `${sign}${text}`;
}

export function toneOf(delta: number | null | undefined, lowerIsBetter: boolean): Tone {
  if (!delta) return "neutral";
  return (delta < 0) === lowerIsBetter ? "good" : "bad";
}

export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

export const CI_LABELS: Record<string, string> = {
  github_actions: "GitHub Actions",
  gitlab_ci: "GitLab CI",
  bitbucket_pipelines: "Bitbucket Pipelines",
  jenkins: "Jenkins",
};

export function ciLabel(kind: string | null | undefined): string {
  if (!kind) return "No CI";
  return CI_LABELS[kind] ?? kind.charAt(0).toUpperCase() + kind.slice(1);
}

export const STATE_LABELS: Record<string, string> = {
  pr_open: "PR open",
  fixed_awaiting_release: "Fixed on master, awaiting release",
  fix_with_ai_running: "Fix with AI running",
  overdue: "Overdue",
};

export const HEALTH_LABELS: Record<string, string> = { at_risk: "At risk", attention: "Attention", healthy: "Healthy" };

export const TIER_LABELS: Record<string, string> = { elite: "Elite", high: "High", medium: "Medium", low: "Low" };

export const SEVERITY_LABELS: Record<string, string> = { critical: "Critical", high: "High", medium: "Medium", low: "Low" };
