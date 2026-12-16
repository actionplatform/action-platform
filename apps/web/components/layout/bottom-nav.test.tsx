import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DESTINATIONS, groupDestinations, visibleDestinations } from "./nav";
import { BottomNav } from "./bottom-nav";

vi.mock("next/navigation", () => ({ usePathname: () => "/hub/abc" }));

describe("Registry navigation", () => {
  afterEach(cleanup);

  it("sits in Workspace after Templates with its hint", () => {
    const workspace = groupDestinations(DESTINATIONS).find((g) => g.name === "Workspace");
    expect(workspace?.items.map((d) => d.label)).toEqual(["Dashboard", "Projects", "Live", "Templates", "Registry"]);
    expect(DESTINATIONS.find((d) => d.href === "/hub")).toMatchObject({ label: "Registry", hint: "Skills, plugins and assets your organization publishes" });
  });

  it("shows Registry in the mobile bar and marks it current on an item page", () => {
    render(<BottomNav />);
    const link = screen.getByRole("link", { name: "Registry" });
    expect(link).toHaveAttribute("href", "/hub");
    expect(link).toHaveAttribute("aria-current", "page");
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

  it("shows Connect in the mobile bar only with connect.manage", () => {
    render(<BottomNav grants={{ "org.manage": true, "connect.manage": true, "settings.manage": true }} />);
    expect(screen.getByRole("link", { name: "Connect" })).toHaveAttribute("href", "/connect");
    cleanup();
    render(<BottomNav grants={{ "org.manage": true, "connect.manage": false, "settings.manage": false }} />);
    expect(screen.queryByRole("link", { name: "Connect" })).toBeNull();
  });
});
