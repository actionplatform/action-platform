import type { AppFinding, Finding, Severity } from "./types";

export const SEVERITY_LABEL: Record<Severity, string> = { critical: "Critical", high: "High", medium: "Medium", low: "Low", unknown: "Unknown" };

const SOURCE_LABEL: Record<string, string> = { osv: "OSV", dependabot: "Dependabot", code_scanning: "Code scanning" };

export function sourceLabel(source: string): string {
  return SOURCE_LABEL[source] ?? source.charAt(0).toUpperCase() + source.slice(1).replace(/_/g, " ");
}

export function sourcesLabel(sources: string[]): string {
  return sources.length ? sources.map(sourceLabel).join(" · ") : "—";
}

export function dateOf(value: string): Date {
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00Z` : value);
}

export function longDate(value: string): string {
  return dateOf(value).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export function weekLabel(start: string): string {
  return dateOf(start).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export function key(f: Finding): string {
  return `${f.id}:${f.package}`;
}

export function versionLabel(f: Finding): string {
  return f.versions.join(", ");
}

export function appsLabel(f: Finding): string {
  const [first, ...rest] = f.apps;
  if (!first) return "—";
  return rest.length ? `${first.name} +${rest.length}` : first.name;
}

export function refLabel(app: AppFinding): string {
  return app.refs.map((r) => (r.kind === "scope" ? `${r.name}${r.version ? ` v${r.version.replace(/^v/, "")}` : ""}` : r.name)).join(" · ");
}

export function runningIn(f: Finding): string {
  const scopes = new Set<string>();
  for (const a of f.apps) for (const r of a.refs) if (r.kind === "scope") scopes.add(`${r.name}${r.version ? ` v${r.version.replace(/^v/, "")}` : ""}`);
  return scopes.size ? [...scopes].join(", ") : "main only";
}

export function nextStep(app: AppFinding): string {
  const scopes = app.deploy_to?.length ? app.deploy_to.join(", ") : "every scope";
  if (app.status === "released") return `Released in ${app.release}. Deploy it to ${scopes}.`;
  if (app.status === "fix_merged") return `Fixed on the default branch. Cut a release, then deploy it to ${scopes}.`;
  return "";
}

export function statusLabel(finding: Finding): string {
  if (finding.status === "fixed") return finding.fixed_at ? `Fixed ${longDate(finding.fixed_at)}` : "Fixed";
  if (finding.status === "released") return "Released · not deployed everywhere";
  if (finding.status === "fix_merged") return "Fix merged · not released";
  return "";
}
