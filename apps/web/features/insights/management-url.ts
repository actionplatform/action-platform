import { isAdmin } from "@/lib/permissions";

export const MANAGEMENT_TABS = [
  { id: "overview", label: "Overview" },
  { id: "delivery", label: "Delivery" },
  { id: "risk", label: "Risk" },
] as const;

export const DASHBOARD_TABS = [{ id: "today", label: "Today" }, ...MANAGEMENT_TABS] as const;

export type DashboardTab = (typeof DASHBOARD_TABS)[number]["id"];
export type ManagementTab = (typeof MANAGEMENT_TABS)[number]["id"];

export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];
export const DEFAULT_PERIOD: Period = 30;

type Raw = string | string[] | undefined;

function first(raw: Raw): string | undefined {
  return Array.isArray(raw) ? raw[0] : raw;
}

export function defaultTab(orgRole: string | null | undefined, teamRoles: string[]): DashboardTab {
  return isAdmin(orgRole) || teamRoles.includes("maintainer") ? "overview" : "today";
}

export function dashboardTabOf(raw: Raw, fallback: DashboardTab): DashboardTab {
  const value = first(raw);
  return DASHBOARD_TABS.find((t) => t.id === value)?.id ?? fallback;
}

export function managementTabOf(raw: Raw): ManagementTab {
  const value = first(raw);
  return MANAGEMENT_TABS.find((t) => t.id === value)?.id ?? "overview";
}

export function periodOf(raw: Raw): Period {
  const value = Number(first(raw));
  return PERIODS.find((p) => p === value) ?? DEFAULT_PERIOD;
}

export function pageOf(raw: Raw): number {
  const value = Number(first(raw));
  return Number.isInteger(value) && value > 0 ? value : 1;
}

export function insightsHref(base: string, tab: string, period: Period, page?: number): string {
  const query = new URLSearchParams({ tab, period: String(period) });
  if (page && page > 1) query.set("page", String(page));
  return `${base}?${query.toString()}`;
}
