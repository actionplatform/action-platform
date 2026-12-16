import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Protection } from "@/lib/protection";
import { ActivityPanel } from "./activity-panel";
import { DependenciesPanel, OperationalLinksPanel, OwnershipPanel, ReadinessPanel } from "./side-panels";

const base = "/projects/p1/apps/a1";

describe("ActivityPanel", () => {
  afterEach(cleanup);

  it("lists the events", () => {
    render(<ActivityPanel events={[{ app_id: "a1", app: "api", project_id: "p1", project: "shop", kind: "deployment", at: "2026-03-03T00:00:00Z", title: "aws 1.5.0", status: "rolled_back", detail: "prod" }]} base={base} />);
    expect(screen.getByRole("link", { name: "aws 1.5.0" })).toHaveAttribute("href", `${base}/deployments`);
    expect(screen.getByText("rolled_back")).toBeInTheDocument();
  });

  it("shows at most three rows", () => {
    const events = [1, 2, 3, 4, 5].map((n) => ({ app_id: "a1", app: "api", project_id: "p1", project: "shop", kind: "release", at: `2026-03-0${n}T00:00:00Z`, title: `v1.${n}.0` }));
    render(<ActivityPanel events={events} base={base} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(3);
    expect(screen.queryByText("v1.4.0")).not.toBeInTheDocument();
  });

  it("says so when there is nothing yet", () => {
    render(<ActivityPanel events={[]} base={base} />);
    expect(screen.getByText("No deployments or releases yet")).toBeInTheDocument();
  });
});

describe("ReadinessPanel", () => {
  afterEach(cleanup);
  const links = { settingsHref: `${base}/settings`, policiesHref: "/policies?project=p1", calendarHref: "/calendar" };
  const active = { enforce: true, source: "app", organization_default: false, branches: ["main"], state: { host: "github", active: true, branches: ["main"], checks: [], rules: [{ rule: "r", label: "r", mode: "native", detail: "" }], drift: [] } } as Protection;

  it("shows protection, deploy approvals and the freezes that reach the app", () => {
    render(<ReadinessPanel data={{ protection: active, approvals: [{ label: "Deploy to critical scopes", required: 2 }], freezes: { timezone: "America/Sao_Paulo", items: [{ id: "f1", name: "Black Friday", starts_at: "2026-11-27T00:00", ends_at: "2026-11-30T00:00", repeat: "none", criticalities: ["critical"], app_ids: [], project_id: null, enabled: true, can_edit: false, created_at: "", updated_at: "" }] } }} {...links} />);
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText("Deploy to critical scopes")).toBeInTheDocument();
    expect(screen.getByText("· 2 approvals")).toBeInTheDocument();
    expect(screen.getByText("Black Friday")).toBeInTheDocument();
    expect(screen.getByText("America/Sao_Paulo")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Policies" })).toHaveAttribute("href", "/policies?project=p1");
  });

  it("offers to request approval while a freeze holds the app", () => {
    const friday = { id: "f1", name: "Black Friday", starts_at: "2026-11-27T00:00", ends_at: "2026-11-30T00:00", repeat: "none" as const, criticalities: ["critical"], app_ids: [], project_id: null, enabled: true, can_edit: false, created_at: "", updated_at: "" };
    render(<ReadinessPanel data={{ protection: active, approvals: [], freezes: { timezone: "UTC", items: [friday], now: "2026-11-28T10:00" } }} {...links} requestHref={`${base}/deployments/new`} />);
    expect(screen.getByText("On now")).toBeInTheDocument();
    expect(screen.getByText(/Only a hotfix release passes/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Request approval" })).toHaveAttribute("href", `${base}/deployments/new`);
    cleanup();
    render(<ReadinessPanel data={{ protection: active, approvals: [], freezes: { timezone: "UTC", items: [friday], now: "2026-11-28T10:00" } }} {...links} />);
    expect(screen.queryByRole("link", { name: "Request approval" })).not.toBeInTheDocument();
    cleanup();
    render(<ReadinessPanel data={{ protection: active, approvals: [], freezes: { timezone: "UTC", items: [friday], now: "2026-12-01T10:00" } }} {...links} requestHref={`${base}/deployments/new`} />);
    expect(screen.queryByText("On now")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Request approval" })).not.toBeInTheDocument();
  });

  it("says when nothing is required or frozen", () => {
    render(<ReadinessPanel data={{ protection: active, approvals: [], freezes: { timezone: "UTC", items: [] } }} {...links} />);
    expect(screen.getByText("Not required")).toBeInTheDocument();
    expect(screen.getByText("None reach this app")).toBeInTheDocument();
  });

  it("hides the rows whose source failed and marks protection unknown", () => {
    render(<ReadinessPanel data={{ protection: null, approvals: null, freezes: null }} {...links} />);
    expect(screen.getByText("Unknown")).toBeInTheDocument();
    expect(screen.queryByText("Deploy approval")).not.toBeInTheDocument();
    expect(screen.queryByText("Freeze windows")).not.toBeInTheDocument();
  });
});

describe("OwnershipPanel", () => {
  afterEach(cleanup);

  it("links the owning team", () => {
    render(<OwnershipPanel team={{ id: "t1", name: "Payments" }} settingsHref="/projects/p1/settings" canAssign />);
    expect(screen.getByRole("link", { name: "Payments" })).toHaveAttribute("href", "/organization/teams/t1");
    expect(screen.queryByRole("link", { name: "Assign a team" })).not.toBeInTheDocument();
  });

  it("offers to assign a team only to people who manage the project", () => {
    render(<OwnershipPanel team={null} settingsHref="/projects/p1/settings" canAssign />);
    expect(screen.getByRole("link", { name: "Assign a team" })).toHaveAttribute("href", "/projects/p1/settings");
    cleanup();
    render(<OwnershipPanel team={null} settingsHref="/projects/p1/settings" canAssign={false} />);
    expect(screen.getByText("No team owns this project.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Assign a team" })).not.toBeInTheDocument();
  });
});

describe("OwnershipPanel contacts", () => {
  afterEach(cleanup);
  const owner = { id: "t1", name: "Payments", oncall: "Payments rotation", supportName: "#payments-help", supportUrl: "https://chat.example.com/c/payments" };

  it("shows the on-call contact and the support channel link", () => {
    render(<OwnershipPanel team={owner} settingsHref="/projects/p1/settings" canAssign={false} />);
    expect(screen.getByText("On call")).toBeInTheDocument();
    expect(screen.getByText("Payments rotation")).toBeInTheDocument();
    const support = screen.getByRole("link", { name: "#payments-help" });
    expect(support).toHaveAttribute("href", "https://chat.example.com/c/payments");
    expect(support).toHaveAttribute("target", "_blank");
  });

  it("links an on-call URL by its host", () => {
    render(<OwnershipPanel team={{ ...owner, oncall: "https://pager.example.com/schedule/1" }} settingsHref="/projects/p1/settings" canAssign={false} />);
    expect(screen.getByRole("link", { name: "pager.example.com" })).toHaveAttribute("href", "https://pager.example.com/schedule/1");
  });

  it("names the support channel by its host when it has no name", () => {
    render(<OwnershipPanel team={{ ...owner, supportName: null }} settingsHref="/projects/p1/settings" canAssign={false} />);
    expect(screen.getByRole("link", { name: "chat.example.com" })).toBeInTheDocument();
  });

  it("hides the rows from viewers when the team has none", () => {
    render(<OwnershipPanel team={{ id: "t1", name: "Payments" }} settingsHref="/projects/p1/settings" canAssign={false} />);
    expect(screen.queryByText("On call")).not.toBeInTheDocument();
    expect(screen.queryByText("Support")).not.toBeInTheDocument();
    expect(screen.queryByText("Not set")).not.toBeInTheDocument();
  });

  it("shows Not set with a link to the team to people who manage it", () => {
    render(<OwnershipPanel team={{ id: "t1", name: "Payments" }} settingsHref="/projects/p1/settings" canAssign={false} canEditTeam />);
    expect(screen.getAllByText("Not set")).toHaveLength(2);
    for (const link of screen.getAllByRole("link", { name: "Edit" })) expect(link).toHaveAttribute("href", "/organization/teams/t1");
  });

  it("shows no contact rows without a team", () => {
    render(<OwnershipPanel team={null} settingsHref="/projects/p1/settings" canAssign canEditTeam />);
    expect(screen.queryByText("On call")).not.toBeInTheDocument();
  });
});

describe("OperationalLinksPanel", () => {
  afterEach(cleanup);
  const links = [
    { kind: "runbook", url: "https://wiki.example.com/runbooks/api", scope: null },
    { kind: "logs", url: "https://logs.example.com/api", scope: null },
    { kind: "metrics", url: "https://metrics.example.com/api?env=prod", scope: "prod" },
    { kind: "docs", url: "https://docs.example.com/api", scope: null },
  ];

  it("lists each link by kind and host, opening in a new tab", () => {
    render(<OperationalLinksPanel links={links} settingsHref={`${base}/settings`} canEdit={false} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    const runbook = screen.getByRole("link", { name: "wiki.example.com" });
    expect(runbook).toHaveAttribute("href", "https://wiki.example.com/runbooks/api");
    expect(runbook).toHaveAttribute("target", "_blank");
    expect(runbook).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByText("Runbook")).toBeInTheDocument();
    expect(screen.getByText("Metrics")).toBeInTheDocument();
  });

  it("marks the links of one scope", () => {
    render(<OperationalLinksPanel links={links} settingsHref={`${base}/settings`} canEdit={false} />);
    const row = screen.getByRole("link", { name: "metrics.example.com" }).closest("li") as HTMLElement;
    expect(within(row).getByText("prod")).toBeInTheDocument();
  });

  it("offers settings to editors when nothing is declared", () => {
    render(<OperationalLinksPanel links={[]} settingsHref={`${base}/settings`} canEdit />);
    expect(screen.getByText(/No links declared/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Add them in settings" })).toHaveAttribute("href", `${base}/settings`);
  });

  it("shows the empty state without the link to viewers", () => {
    render(<OperationalLinksPanel links={[]} settingsHref={`${base}/settings`} canEdit={false} />);
    expect(screen.getByText(/No links declared/)).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});

describe("DependenciesPanel", () => {
  afterEach(cleanup);

  it("lists services with their provider", () => {
    render(<DependenciesPanel dependencies={[{ name: "db", provider: "aws-rds" }, { name: "cache", provider: null }]} />);
    const items = screen.getAllByRole("listitem");
    expect(within(items[0]).getByText("aws-rds")).toBeInTheDocument();
    expect(within(items[1]).getByText("cache")).toBeInTheDocument();
  });

  it("says none are declared", () => {
    render(<DependenciesPanel dependencies={[]} />);
    expect(screen.getByText(/No services declared in/)).toBeInTheDocument();
  });
});
