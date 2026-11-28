export const SEVERITIES = ["critical", "high", "medium", "low", "unknown"] as const;
export type Severity = (typeof SEVERITIES)[number];

export const FILTERS = ["all", "prod", "fixable"] as const;
export type Filter = (typeof FILTERS)[number];

export type Ref = { kind: "branch" | "scope"; name: string; version?: string | null };
export type FixPr = { number: number; url: string };
export type AppFinding = { app_id: string; name: string; refs: Ref[]; path: string[]; fix_pr: FixPr | null };
export type AcceptedRisk = { reason: string; until: string; by: string };

export type Finding = {
  id: string;
  aliases: string[];
  package: string;
  ecosystem: string;
  versions: string[];
  severity: Severity;
  cvss: number | null;
  summary: string;
  direct: boolean;
  fixed_in: string | null;
  in_production: boolean;
  first_seen: string;
  accepted_risk: AcceptedRisk | null;
  apps: AppFinding[];
  references: string[];
};

export type Summary = { critical: number; high: number; medium: number; low: number; total: number; in_production: number; fixable: number; median_days_to_fix: number | null };

export type Report = {
  scanned_at: string | null;
  scanning: boolean;
  summary: Summary;
  filters: Record<Filter, number>;
  items: Finding[];
  total: number;
  page: number;
  per_page: number;
};

export type AppSecurity = {
  app_id: string;
  name: string;
  critical: number;
  high: number;
  medium: number;
  low: number;
  production: { scope: string; version: string } | null;
  sources: string[];
  scanned_at: string | null;
  error: string | null;
};

export type TrendWeek = { start: string; opened: number; fixed: number };

export type RiskInput = { vuln_id: string; app_id: string | null; reason: string; until: string };
