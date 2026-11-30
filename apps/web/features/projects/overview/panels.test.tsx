import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Protection } from "@/lib/protection";
import { ActivityPanel } from "./activity-panel";
import { EnvironmentsPanel } from "./environments-panel";
import type { Environment } from "./model";
import { DependenciesPanel, OwnershipPanel, ReadinessPanel } from "./side-panels";

const base = "/projects/p1/apps/a1";

const prod: Environment = { name: "prod", kind: "web", criticality: "critical", running: [{ target: "aws", version: "1.4.0", at: "2026-03-02T00:00:00Z" }], last: { target: "aws", version: "1.5.0", status: "failure", at: "2026-03-03T00:00:00Z", jobId: "j9" } };
const staging: Environment = { name: "staging", kind: "web", criticality: "test", running: [], last: null };

describe("EnvironmentsPanel", () => {
  afterEach(cleanup);

  it("shows the running version and links the last deployment to its job", () => {
    render(<EnvironmentsPanel environments={[prod, staging]} history base={base} canAddScope={false} />);
    expect(screen.getByText("1.4.0")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "1.5.0" })).toHaveAttribute("href", `${base}/deployments/j9`);
    expect(screen.getByText("failure")).toBeInTheDocument();
    expect(screen.getByText("Not deployed")).toBeInTheDocument();
  });

  it("offers to add a scope only to people who can", () => {
    render(<EnvironmentsPanel environments={[]} history base={base} canAddScope />);
    expect(screen.getByText("No scopes registered")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Add a scope" })).toHaveAttribute("href", `${base}/scopes/new`);
    cleanup();
    render(<EnvironmentsPanel environments={[]} history base={base} canAddScope={false} />);
    expect(screen.queryByRole("link", { name: "Add a scope" })).not.toBeInTheDocument();
  });

  it("does not claim a scope is undeployed when the history is capped", () => {
    render(<EnvironmentsPanel environments={[staging]} history capped base={base} canAddScope={false} />);
    expect(screen.queryByText("Not deployed")).not.toBeInTheDocument();
    expect(screen.getByText("Not in recent history")).toBeInTheDocument();
  });

  it("does not claim a scope is undeployed when the history failed to load", () => {
    render(<EnvironmentsPanel environments={[staging]} history={false} base={base} canAddScope={false} />);
    expect(screen.queryByText("Not deployed")).not.toBeInTheDocument();
    expect(screen.getByText("Deployment history is unavailable right now.")).toBeInTheDocument();
  });
});

describe("ActivityPanel", () => {
  afterEach(cleanup);

  it("lists the events", () => {
    render(<ActivityPanel events={[{ app_id: "a1", app: "api", project_id: "p1", project: "shop", kind: "deployment", at: "2026-03-03T00:00:00Z", title: "aws 1.5.0", status: "rolled_back", detail: "prod" }]} base={base} />);
    expect(screen.getByRole("link", { name: "aws 1.5.0" })).toHaveAttribute("href", `${base}/deployments`);
    expect(screen.getByText("rolled_back")).toBeInTheDocument();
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
