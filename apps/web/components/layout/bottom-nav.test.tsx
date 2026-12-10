import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DESTINATIONS, groupDestinations } from "./nav";
import { BottomNav } from "./bottom-nav";

vi.mock("next/navigation", () => ({ usePathname: () => "/hub/abc" }));

describe("Registry navigation", () => {
  afterEach(cleanup);

  it("sits in Workspace right after Templates with its hint", () => {
    const workspace = groupDestinations(DESTINATIONS).find((g) => g.name === "Workspace");
    expect(workspace?.items.map((d) => d.label)).toEqual(["Dashboard", "Projects", "Templates", "Registry"]);
    expect(DESTINATIONS.find((d) => d.href === "/hub")).toMatchObject({ label: "Registry", hint: "Skills, plugins and assets your organization publishes" });
  });

  it("shows Registry in the mobile bar and marks it current on an item page", () => {
    render(<BottomNav />);
    const link = screen.getByRole("link", { name: "Registry" });
    expect(link).toHaveAttribute("href", "/hub");
    expect(link).toHaveAttribute("aria-current", "page");
  });
});
