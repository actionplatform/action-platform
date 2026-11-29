import type { AppSecurity, Finding, Report } from "./types";

export function finding(over: Partial<Finding> = {}): Finding {
  return {
    id: "CVE-2026-40112",
    aliases: [],
    package: "starlette",
    ecosystem: "PyPI",
    versions: ["0.38.2"],
    severity: "critical",
    cvss: 9.1,
    summary: "Crafted multipart requests exhaust the worker.",
    direct: false,
    scope: "runtime",
    fixed_in: "0.47.1",
    in_production: true,
    first_seen: "2026-11-25T10:00:00Z",
    accepted_risk: null,
    status: "open",
    apps: [{ app_id: "a1", name: "owline-api", status: "open", deploy_to: [], refs: [{ kind: "branch", name: "main" }, { kind: "scope", name: "prod", version: "1.4.2" }], path: ["fastapi 0.115.0", "starlette 0.38.2"], fix_pr: null }],
    references: [],
    ...over,
  };
}

export const SUMMARY = { critical: 1, high: 2, medium: 3, low: 1, total: 7, in_production: 5, fixable: 6, median_days_to_fix: 4 };

export function report(over: Partial<Report> = {}): Report {
  const items = over.items ?? [finding()];
  return { scanned_at: "2026-11-28T22:00:00Z", scanning: false, summary: SUMMARY, filters: { all: 7, prod: 5, fixable: 6, fixed: 0 }, items, total: items.length, page: 1, per_page: 25, ...over };
}

export const APPS: AppSecurity[] = [
  { app_id: "a1", name: "owline-api", critical: 1, high: 0, medium: 1, low: 0, production: { scope: "prod", version: "1.4.2" }, sources: ["osv", "dependabot"], scanned_at: "2026-11-28T22:00:00Z", error: null },
  { app_id: "a2", name: "owline-app", critical: 0, high: 0, medium: 0, low: 0, production: null, sources: ["osv"], scanned_at: null, error: "no lockfile found" },
];
