import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DESTINATIONS, groupDestinations, visibleDestinations } from "./nav";
import { BottomNav } from "./bottom-nav";
import { ProjectScopeMarker, ScopeProvider, AppScopeMarker, useScope } from "./scope";

const nav = vi.hoisted(() => ({ pathname: "/hub/abc" }));
vi.mock("next/navigation", () => ({ usePathname: () => nav.pathname }));

function Probe() {
  const { navOpen } = useScope();

  return <span data-testid="open">{String(navOpen)}</span>;
}

function bar(pathname: string, markers: ReactNode = null) {
  nav.pathname = pathname;
  render(
    <ScopeProvider>
      {markers}
      <BottomNav />
      <Probe />
    </ScopeProvider>,
  );

  return within(screen.getByRole("navigation", { name: "Main" }));
}

function labels(view: ReturnType<typeof bar>) {
  return [...view.getAllByRole("link"), view.getByRole("button", { name: "More" })].map((e) => e.getAttribute("aria-label") ?? e.textContent);
}

describe("Registry navigation", () => {
  afterEach(cleanup);

  it("sits in Workspace after Templates with its hint", () => {
    const workspace = groupDestinations(DESTINATIONS).find((g) => g.name === "Workspace");
    expect(workspace?.items.map((d) => d.label)).toEqual(["Dashboard", "Projects", "Live", "Templates", "Registry"]);
    expect(DESTINATIONS.find((d) => d.href === "/hub")).toMatchObject({ label: "Registry", hint: "Skills, plugins and assets your organization publishes" });
  });

  it("shows Registry in the mobile bar and marks it current on an item page", () => {
    const link = bar("/hub/abc").getByRole("link", { name: "Registry" });
    expect(link).toHaveAttribute("href", "/hub");
    expect(link).toHaveAttribute("aria-current", "page");
  });

  it("lists the organization items then More", () => {
    expect(labels(bar("/dashboard"))).toEqual(["Organization", "Projects", "Dashboard", "Live", "Templates", "Registry", "More"]);
  });

  it("lists the project items and links Team to the owning team", () => {
    const view = bar("/projects/p1", <ProjectScopeMarker projectId="p1" teamId="t9" manage />);
    expect(labels(view)).toEqual(["Overview", "Apps", "Settings", "Team", "More"]);
    expect(view.getByRole("link", { name: "Team" })).toHaveAttribute("href", "/organization/teams/t9");
    expect(view.getByRole("link", { name: "Apps" })).toHaveAttribute("aria-current", "page");
    expect(view.getByRole("link", { name: "Settings" })).toHaveAttribute("href", "/projects/p1/settings");
  });

  it("falls back to the teams list without a team", () => {
    const view = bar("/projects/p1/security", <ProjectScopeMarker projectId="p1" teamId={null} manage />);
    expect(view.getByRole("link", { name: "Team" })).toHaveAttribute("href", "/organization/teams");
  });

  it("hides project Settings without project.manage", () => {
    const view = bar("/projects/p1", <ProjectScopeMarker projectId="p1" teamId={null} manage={false} />);
    expect(view.queryByRole("link", { name: "Settings" })).toBeNull();
  });

  it("lists the app items inside an app", () => {
    const view = bar("/projects/p1/apps/a1/releases", <AppScopeMarker projectId="p1" projectName="P" appId="a1" appName="web" />);
    expect(labels(view)).toEqual(["Overview", "Releases", "Deployments", "Pipelines", "More"]);
    expect(view.getByRole("link", { name: "Releases" })).toHaveAttribute("aria-current", "page");
    expect(view.getByRole("link", { name: "Overview" })).not.toHaveAttribute("aria-current");
    expect(view.getByRole("link", { name: "Pipelines" })).toHaveAttribute("href", "/projects/p1/apps/a1/pipelines");
  });

  it("opens the drawer from More", () => {
    const view = bar("/dashboard");
    expect(screen.getByTestId("open")).toHaveTextContent("false");
    fireEvent.click(view.getByRole("button", { name: "More" }));
    expect(screen.getByTestId("open")).toHaveTextContent("true");
  });
  it("lists Connect in Organization between Team and Settings", () => {
    const organization = groupDestinations(visibleDestinations({ "org.manage": true, "connect.manage": true, "settings.manage": true })).find((g) => g.name === "Organization");
    expect(organization?.items.map((d) => d.label)).toEqual(["Team", "Connect", "Settings"]);
    expect(DESTINATIONS.some((d) => d.group === "Integrations")).toBe(false);
  });

  it("drops Connect without connect.manage", () => {
    expect(visibleDestinations({}).map((d) => d.label)).not.toContain("Connect");
    expect(visibleDestinations({ "org.manage": true, "connect.manage": false, "settings.manage": false }).map((d) => d.label)).not.toContain("Connect");
    expect(visibleDestinations({ "org.manage": true, "connect.manage": true, "settings.manage": true }).map((d) => d.label)).toContain("Connect");
  });
});
