import type { Schemas } from "./api";
import { v1 } from "./v1";

export type Dashboard = Schemas["Dashboard"];
export type DashboardEvent = Schemas["Event"];
export type ActiveDeployment = Schemas["ActiveDeployment"];
export type Timeline = Schemas["Timeline"];
export type Insights = Schemas["Insights"];
export type InsightsOverview = Schemas["InsightsOverview"];
export type InsightsDelivery = Schemas["InsightsDelivery"];
export type InsightsRisk = Schemas["InsightsRisk"];
export type InsightsVulnerability = Schemas["InsightsVulnerability"];
export type InsightsGovernance = Schemas["InsightsGovernance"];
export type InsightsSection = "overview" | "delivery" | "risk";

export async function dashboardOf(tz?: string): Promise<Dashboard> {
  return v1.dashboard(tz);
}

export async function timelineOf(projectId: string, appId: string, tag: string): Promise<Timeline> {
  return v1.timeline(projectId, appId, tag);
}

export async function insightsOf(scope: "org" | "project", section: InsightsSection, period: number, page = 1, id?: string): Promise<Insights> {
  return v1.insights({ scope, section, period, page, ...(id ? { id } : {}) });
}
