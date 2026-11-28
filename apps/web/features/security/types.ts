import type { Schemas } from "@/lib/api";

export const FILTERS = ["all", "prod", "fixable"] as const;
export type Filter = (typeof FILTERS)[number];

export type Severity = Schemas["Vulnerability"]["severity"];
export type Finding = Schemas["Vulnerability"];
export type AppFinding = Schemas["VulnerableApp"];
export type Summary = Schemas["SecuritySummary"];
export type Report = Schemas["ProjectSecurity"];
export type AppSecurity = Schemas["AppSecurity"];
export type TrendWeek = Schemas["SecurityWeek"];
export type RiskInput = Schemas["AcceptRiskRequest"];
