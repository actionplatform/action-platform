import type { Schemas } from "@/lib/api";

export const FILTERS = ["all", "prod", "fixable", "fixed"] as const;
export type Filter = (typeof FILTERS)[number];

export type Severity = Schemas["Vulnerability"]["severity"];
export type Finding = Schemas["Vulnerability"];
export type AppFinding = Schemas["VulnerableApp"];
export type Status = Schemas["Vulnerability"]["status"];
export type Summary = Schemas["SecuritySummary"];
export type Report = Schemas["ProjectSecurity"];
export type AppSecurity = Schemas["AppSecurity"];
export type TrendWeek = Schemas["SecurityWeek"];
export type RiskInput = Schemas["AcceptRiskRequest"];
export type ScanState = Schemas["SecurityScanState"];
export type FixQueued = Schemas["SecurityFixQueued"];
export type FixPr = Schemas["FixPullRequest"];
export type FixJob = { status: string; error: string | null; pull_request: FixPr | null; skipped: string | null; left: { package: string; lockfile: string; reason: string }[] };
