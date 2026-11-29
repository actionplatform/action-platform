import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Insights, InsightsVulnerability } from "@/lib/insights";
import { duration, percent, signed, toneOf } from "./management-format";
import { InsightsTabs, PeriodPicker } from "./management-parts";
import { DASHBOARD_TABS, dashboardTabOf, defaultTab, insightsHref, MANAGEMENT_TABS, managementTabOf, pageOf, periodOf } from "./management-url";
import { ManagementView } from "./management-view";

afterEach(cleanup);

const share = (count: number, total: number) => ({ count, total, share: total ? count / total : null });
const governance = { on_platform: share(1, 2), protected_branch: share(1, 2), conventional_commits: share(9, 10), with_ci: share(2, 2), deploy_by_tag: share(3, 3), reviewed: share(1, 2) };
const weeks = Array.from({ length: 12 }, (_, i) => ({ start: `2026-09-${String(7 + i).padStart(2, "0")}`, value: i }));
const stat = (value: number | null, previous: number | null = null) => ({ value, previous, delta: value !== null && previous !== null ? value - previous : null, total: null });

const vuln = (over: Partial<InsightsVulnerability> = {}): InsightsVulnerability => ({
  app_id: "a1",
  app: "api",
  project_id: "p1",
  project: "Core",
  vuln_id: "GHSA-1",
  package: "minimist",
  versions: ["1.2.5"],
  severity: "critical",
  open_days: 10,
  sla_days: 7,
  overdue: true,
  state: "overdue",
  ...over,
});

function insights(over: Partial<Insights> = {}): Insights {
  return {
    scope: "org",
    section: "overview",
    period: 30,
    start: "2026-10-28T12:00:00Z",
    end: "2026-11-27T12:00:00Z",
    previous_start: "2026-09-28T12:00:00Z",
    collecting_since: "2026-11-01T00:00:00Z",
    collecting: [],
    overview: {
      kpis: {
        deploys: stat(12, 8),
        change_failure_rate: stat(0.1, 0.2),
        lead_time: stat(2 * 86400, 3 * 86400),
        time_to_restore: stat(3600, null),
        open_vulnerabilities: stat(2, 1),
        apps_on_platform: { value: 1, total: 2, previous: null, delta: null },
      },
      weekly: weeks.map((w) => ({ start: w.start, success: 3, failed: 1 })),
      attention: {
        overdue_critical: { items: [vuln()], total: 1 },
        stalled_releases: { items: [{ app_id: "a2", app: "web", project_id: "p1", project: "Core", tag: "v1.0.0", days_since_tag: 9, commits: 4, more: false }], total: 1, days: 7 },
        without_ci: { items: [], total: 0 },
        off_platform: { items: [{ app_id: "a2", app: "web", project_id: "p1", project: "Core" }], total: 1 },
      },
      projects: { items: [{ project_id: "p1", project: "Core", health: "at_risk", apps: 2, deploys: 12, change_failure_rate: 0.1, lead_time: 2 * 86400, critical: 1, high: 1, gitflow: 0.9 }], total: 1, page: 1, per_page: 25 },
    },
    delivery: null,
    risk: null,
    ...over,
  };
}

const delivery = (): Insights["delivery"] => ({
  dora: {
    deploy_frequency: { value: 0.4, tier: "high", weeks },
    lead_time: { value: 2 * 86400, tier: "high", weeks },
    change_failure_rate: { value: 0.1, tier: "elite", weeks },
    time_to_restore: { value: 3600, tier: "high", weeks },
  },
  stages: { code_to_pr: 86400, review_wait: 2 * 86400, ci_and_merge: 3600, merge_to_prod: 86400 },
  cadence: [{ project_id: "p1", project: "Core", count: 1, releases: [{ tag: "v1.0.0", app: "api", at: "2026-11-20T00:00:00Z" }] }],
  ci: { items: [{ app_id: "a1", app: "api", project_id: "p1", project: "Core", ci: "github_actions", runs: 10, success_rate: 0.9, median_duration_ms: 125000, default_branch_red: 1, open_pull_requests: 2 }], total: 1, page: 1, per_page: 25 },
});

const risk = (items: InsightsVulnerability[], over: Partial<NonNullable<Insights["risk"]>> = {}): Insights["risk"] => ({
  severity: { critical: 1, high: 1, medium: 0, low: 0 },
  sla: [
    { severity: "critical", days: 7, fixed: 2, within: 1, open: 1, overdue: 1 },
    { severity: "high", days: 30, fixed: 0, within: 0, open: 1, overdue: 0 },
  ],
  aging: [
    { bucket: "0-7", count: 1 },
    { bucket: "8-30", count: 1 },
    { bucket: "31-90", count: 0 },
    { bucket: "90+", count: 0 },
  ],
  vulnerabilities: { items, total: items.length, page: 1, per_page: 25, redacted: items.some((v) => !v.package) },
  governance,
  by_team: null,
  ...over,
});

describe("URL state", () => {
  it("opens on Overview for maintainers, admins and owners and on Today for everyone else", () => {
    expect(defaultTab("owner", [])).toBe("overview");
    expect(defaultTab("admin", [])).toBe("overview");
    expect(defaultTab("member", ["viewer", "maintainer"])).toBe("overview");
    expect(defaultTab("member", ["deployer", "developer", "viewer"])).toBe("today");
    expect(defaultTab("member", [])).toBe("today");
  });

  it("reads the tab, the period and the page from the query and falls back on anything else", () => {
    expect(dashboardTabOf("delivery", "today")).toBe("delivery");
    expect(dashboardTabOf(["risk", "today"], "today")).toBe("risk");
    expect(dashboardTabOf("people", "overview")).toBe("overview");
    expect(dashboardTabOf(undefined, "today")).toBe("today");
    expect(managementTabOf("today")).toBe("overview");
    expect(periodOf("90")).toBe(90);
    expect(periodOf("7")).toBe(7);
    expect(periodOf("14")).toBe(30);
    expect(periodOf(undefined)).toBe(30);
    expect(pageOf("3")).toBe(3);
    expect(pageOf("-1")).toBe(1);
  });

  it("writes the tab and the period into the link", () => {
    expect(insightsHref("/dashboard", "delivery", 90)).toBe("/dashboard?tab=delivery&period=90");
    expect(insightsHref("/projects/p1/insights", "risk", 7, 2)).toBe("/projects/p1/insights?tab=risk&period=7&page=2");
  });
});

describe("tabs and period", () => {
  it("lists Today, Overview, Delivery and Risk, marks the open one and keeps the period", () => {
    render(<InsightsTabs label="Dashboard" base="/dashboard" tabs={DASHBOARD_TABS} active="delivery" period={90} />);
    const tabs = screen.getAllByRole("tab");

    expect(tabs.map((t) => t.textContent)).toEqual(["Today", "Overview", "Delivery", "Risk"]);
    expect(tabs.map((t) => t.getAttribute("aria-selected"))).toEqual(["false", "false", "true", "false"]);
    expect(tabs[3].getAttribute("href")).toBe("/dashboard?tab=risk&period=90");
    expect(screen.getByRole("navigation", { name: "Dashboard" }).className).toContain("overflow-x-auto");
  });

  it("the project page has the three management tabs", () => {
    render(<InsightsTabs label="Project" base="/projects/p1/insights" tabs={MANAGEMENT_TABS} active="overview" period={30} />);

    expect(screen.getAllByRole("tab").map((t) => t.getAttribute("href"))).toEqual(["/projects/p1/insights?tab=overview&period=30", "/projects/p1/insights?tab=delivery&period=30", "/projects/p1/insights?tab=risk&period=30"]);
  });

  it("the period picker keeps the tab", () => {
    render(<PeriodPicker base="/dashboard" tab="risk" period={30} />);
    const links = within(screen.getByRole("group", { name: "Period" })).getAllByRole("link");

    expect(links.map((l) => l.textContent)).toEqual(["7 days", "30 days", "90 days"]);
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/dashboard?tab=risk&period=7", "/dashboard?tab=risk&period=30", "/dashboard?tab=risk&period=90"]);
    expect(links[1].getAttribute("aria-current")).toBe("true");
  });
});

describe("overview", () => {
  it("shows the KPIs with their deltas, what needs attention and the scorecard", () => {
    render(<ManagementView data={insights()} tab="overview" base="/dashboard" period={30} />);

    expect(screen.getByText("Production deploys").parentElement?.textContent).toContain("+4");
    expect(screen.getByText("Change failure rate").parentElement?.textContent).toContain("−10 pp");
    expect(screen.getByText("1 of 2")).toBeTruthy();
    expect(screen.getByText("Critical vuln open 10 days in api")).toBeTruthy();
    expect(screen.getByText("Release of web stalled")).toBeTruthy();
    expect(screen.getByText("At risk")).toBeTruthy();
  });

  it("says collecting since the date instead of a number while no review data exists", () => {
    const data = insights({ collecting: ["lead_time", "stages", "reviewed"] });
    data.overview!.kpis.lead_time = stat(null, null);
    data.overview!.projects.items[0].lead_time = null;
    render(<ManagementView data={data} tab="overview" base="/dashboard" period={30} />);

    expect(screen.getByText("Lead time (median)").parentElement?.textContent).toContain("Collecting since Nov 1, 2026");
    expect(screen.getByText("Collecting")).toBeTruthy();
  });
});

describe("delivery", () => {
  it("shows the DORA tiers, the stages, the cadence and CI health", () => {
    render(<ManagementView data={insights({ section: "delivery", overview: null, delivery: delivery() })} tab="delivery" base="/dashboard" period={30} />);

    expect(screen.getByText("Deploy frequency").parentElement?.textContent).toContain("High");
    expect(screen.getByText("Change failure rate").parentElement?.textContent).toContain("Elite");
    expect(screen.getByText("PR waiting for review").parentElement?.textContent).toContain("2 days");
    expect(screen.getByText("1 release")).toBeTruthy();
    expect(screen.getByText("GitHub Actions")).toBeTruthy();
    expect(screen.getByText("2m 05s")).toBeTruthy();
  });

  it("says collecting for the stages while no review data exists", () => {
    const d = delivery()!;
    d.stages = { code_to_pr: null, review_wait: null, ci_and_merge: null, merge_to_prod: null };
    d.dora.lead_time = { value: null, tier: null, weeks };
    render(<ManagementView data={insights({ section: "delivery", overview: null, delivery: d, collecting: ["lead_time", "stages", "reviewed"] })} tab="delivery" base="/dashboard" period={30} />);

    expect(screen.getAllByText("Collecting since Nov 1, 2026")).toHaveLength(2);
  });
});

describe("risk", () => {
  it("shows the package and version to developers and above", () => {
    render(<ManagementView data={insights({ section: "risk", overview: null, risk: risk([vuln(), vuln({ app: "web", package: "lodash", severity: "high", state: "pr_open", overdue: false })]) })} tab="risk" base="/dashboard" period={30} />);

    expect(screen.getByRole("columnheader", { name: "Package" })).toBeTruthy();
    expect(screen.getByText("minimist 1.2.5")).toBeTruthy();
    expect(screen.getByText("PR open")).toBeTruthy();
    expect(screen.queryByText("Package and version are hidden for viewers.")).toBeNull();
    expect(screen.queryByText("Governance by team")).toBeNull();
  });

  it("a viewer gets the counts and the SLA without package or version", () => {
    const hidden = vuln({ vuln_id: null, package: null, versions: null });
    render(<ManagementView data={insights({ section: "risk", overview: null, risk: risk([hidden]) })} tab="risk" base="/dashboard" period={30} />);

    expect(screen.queryByRole("columnheader", { name: "Package" })).toBeNull();
    expect(screen.getByText("Package and version are hidden for viewers.")).toBeTruthy();
    expect(screen.queryByText(/minimist/)).toBeNull();
    expect(screen.getByText("Critical fixed within 7 days").parentElement?.textContent).toContain("1 of 2");
    expect(screen.getByText("Overdue")).toBeTruthy();
  });

  it("compares teams only when the API sends the comparison", () => {
    const byTeam = [{ team_id: "t1", team: "Platform", projects: 2, ...governance }, { team_id: null, team: null, projects: 1, ...governance }];
    render(<ManagementView data={insights({ section: "risk", overview: null, risk: risk([vuln()], { by_team: byTeam }) })} tab="risk" base="/dashboard" period={30} />);

    expect(screen.getByText("Governance by team")).toBeTruthy();
    expect(screen.getByText("Platform")).toBeTruthy();
    expect(screen.getByText("No team")).toBeTruthy();
  });

  it("says collecting for PRs with review while no review data exists", () => {
    render(<ManagementView data={insights({ section: "risk", overview: null, risk: risk([]), collecting: ["lead_time", "stages", "reviewed"] })} tab="risk" base="/dashboard" period={30} />);

    expect(screen.getByText("PRs with review").parentElement?.textContent).toContain("Collecting since Nov 1, 2026");
  });
});

describe("format", () => {
  it("durations, percentages and deltas", () => {
    expect(duration(45)).toBe("45 s");
    expect(duration(38 * 60)).toBe("38 min");
    expect(duration(5 * 3600)).toBe("5 h");
    expect(duration(86400)).toBe("1 day");
    expect(duration(1.4 * 86400)).toBe("1.4 days");
    expect(duration(null)).toBe("—");
    expect(percent(0.094)).toBe("9%");
    expect(signed(-0.03, "ratio")).toBe("−3 pp");
    expect(signed(3, "count")).toBe("+3");
    expect(signed(null, "count")).toBeNull();
    expect(toneOf(-1, true)).toBe("good");
    expect(toneOf(1, true)).toBe("bad");
    expect(toneOf(0, true)).toBe("neutral");
  });
});
